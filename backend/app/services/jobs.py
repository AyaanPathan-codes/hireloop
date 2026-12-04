"""Jobs: manual paste, skill extraction (LLM, once per job), search, fit labels (build step 4)."""
import hashlib
import logging
import uuid
from dataclasses import dataclass

from sqlalchemy import Select, func, literal_column, or_, select
from sqlalchemy.orm import Session

from app.models import Job, JobSkill, Profile, User
from app.schemas.job import ExtractedJob, FitOut, JobBasicsIn, JobDetail, JobPage, JobSkillOut, JobSummary, ManualJobIn
from app.services import experience, fit, job_queue, job_url, llm
from app.services.profile import get_or_create_skills, profile_skill_names
from app.services.skills import normalize

log = logging.getLogger("hireloop.jobs")
PAGE_SIZE = 20
LEVELS = ("fresher", "junior", "mid", "senior", "unknown")


def description_hash(text: str) -> str:
    return hashlib.sha256(" ".join(text.lower().split()).encode()).hexdigest()


def first_line_title(description: str) -> str | None:
    """Fallback when the LLM gives no title: 'SDE 1 | Razorpay | Bengaluru' -> 'SDE 1'."""
    for line in description.splitlines():
        line = line.strip()
        if line:
            part = line.split("|")[0].strip(" -–—:")
            words = part.split()
            return part if 1 <= len(words) <= 10 and len(part) <= 120 and not part.endswith(".") else None
    return None


def _apply_experience(job: Job, info: experience.ExperienceInfo) -> None:
    job.experience_min_years = info.min_years
    job.experience_max_years = info.max_years
    job.experience_label = info.label
    job.fit_warning = info.fit_warning


def find_by_url(db: Session, user: User, url: str) -> Job | None:
    """The same link added twice by the same user is one job (no second fetch)."""
    return db.scalar(select(Job).where(Job.created_by == user.id, Job.source_url == url).limit(1))


def create_manual(db: Session, user: User, data: ManualJobIn) -> Job:
    if data.source_url:
        data.source_url = job_url.canonical_url(data.source_url)
        if (same_link := find_by_url(db, user, data.source_url)) is not None:
            return same_link
    digest = description_hash(data.description)
    source_id = f"{user.id}:{digest[:40]}"
    existing = db.scalar(select(Job).where(Job.source == "manual", Job.source_id == source_id))
    if existing:  # same paste again: reuse, retry extraction if it failed
        if existing.analysis_status == "failed":
            existing.analysis_status = "pending"
            db.commit()
            job_queue.enqueue(db, "extract_job", {"job_id": str(existing.id)}, user_id=user.id)
        return existing

    job = Job(source="manual", source_id=source_id, source_url=data.source_url, created_by=user.id,
              title=data.title, company=data.company, location=data.location,
              description=data.description, description_hash=digest, analysis_status="pending")
    _apply_experience(job, experience.detect(data.title or "", data.description))
    db.add(job)
    db.commit()
    job_queue.enqueue(db, "extract_job", {"job_id": str(job.id)}, user_id=user.id)
    return job


def extract_task(payload: dict, db: Session) -> dict:
    """Worker handler: skills + missing title/company/location; LLM experience only if rules were vague."""
    job = db.get(Job, uuid.UUID(payload["job_id"]))
    if job is None:
        return {"skipped": "job deleted"}
    header = "\n".join(f"{k}: {v}" for k, v in
                       (("Title", job.title), ("Company", job.company), ("Location", job.location)) if v)
    try:
        out = llm.generate("extract_job", ExtractedJob, f"{header}\n\n{job.description}".strip())
    except llm.LLMError as e:
        if e.retryable and not job_queue.is_last_attempt(payload):
            raise  # rate limit / outage: the queue tries again in a minute or two
        log.warning("extract_job %s failed: %s", job.id, e)
        job.analysis_status = "failed"
        db.commit()
        return {"status": "failed"}

    job.title = job.title or (out.title or "")[:300] or first_line_title(job.description)
    job.company = job.company or (out.company or "")[:200] or None
    job.location = job.location or (out.location or "")[:200] or None

    rules = experience.detect(job.title or "", job.description)
    _apply_experience(job, rules if not rules.vague else
                      experience.from_estimate(out.experience_min_years, out.experience_max_years))

    rows: dict[str, tuple[str, str, int | None]] = {}  # normalized -> (name, importance, alt_group)
    for i, sk in enumerate(out.skills):
        names = [n for n in [sk.name, *sk.alternatives] if n.strip()]
        if not names:
            continue
        importance = "nice_to_have" if sk.importance == "nice_to_have" else "required"
        group = i if len(names) > 1 else None
        for name in names:
            key = normalize(name)
            prev = rows.get(key)
            if prev is None or (prev[1] != "required" and importance == "required"):  # required wins
                rows[key] = (name, importance, group)
    skills = get_or_create_skills(db, [v[0] for v in rows.values()])[:40]
    job.skills = [JobSkill(skill_id=sk.id, importance=rows[sk.normalized_name][1],
                           alt_group=rows[sk.normalized_name][2]) for sk in skills]
    job.analysis_status = "ready"
    db.commit()
    return {"status": "ready", "skills": len(job.skills)}


def update_basics(db: Session, user: User, job_id: uuid.UUID, data: JobBasicsIn) -> Job | None:
    """Fix the title, company or city of a job the user added. Shared (fetched) jobs are read-only."""
    job = db.scalar(select(Job).where(Job.id == job_id, Job.created_by == user.id))
    if job is None:
        return None
    for field in data.model_fields_set:
        setattr(job, field, getattr(data, field) or None)
    if "title" in data.model_fields_set:
        _apply_experience(job, experience.detect(job.title or "", job.description))
    db.commit()
    return job


# ---- reading ------------------------------------------------------------------------------

@dataclass
class UserContext:
    years: float | None
    skill_keys: set[str]


def user_context(db: Session, user: User) -> UserContext:
    p = db.get(Profile, user.id)
    years = float(p.years_experience) if p and p.years_experience is not None else None
    return UserContext(years, {normalize(n) for n in profile_skill_names(db, user.id)})


def _visible(user_id: uuid.UUID) -> Select:
    return select(Job).where(or_(Job.source != "manual", Job.created_by == user_id))


def _fit(job: Job, ctx: UserContext) -> fit.Fit | None:
    if job.analysis_status != "ready":
        return None
    groups: dict[object, list[tuple[str, str]]] = {}
    for js in sorted(job.skills, key=lambda x: x.skill.name.lower()):
        if js.importance == "required":
            groups.setdefault(js.alt_group if js.alt_group is not None else js.skill_id, []).append(
                (js.skill.normalized_name, js.skill.name))
    return fit.compute(ctx.years, ctx.skill_keys, job.experience_min_years, list(groups.values()))


def _summary_fields(job: Job, ctx: UserContext) -> dict:
    f = _fit(job, ctx)
    return dict(
        id=str(job.id), source=job.source, title=job.title, company=job.company, location=job.location,
        experience_label=job.experience_label, experience_min_years=job.experience_min_years,
        experience_max_years=job.experience_max_years, fit_warning=job.fit_warning,
        analysis_status=job.analysis_status, created_at=job.created_at,
        fit=FitOut(label=f.label, reasons=f.reasons, have=f.have, missing=f.missing) if f else None,
    )


def get_detail(db: Session, user: User, job_id: uuid.UUID) -> JobDetail | None:
    job = db.scalar(_visible(user.id).where(Job.id == job_id))
    if job is None:
        return None
    ctx = user_context(db, user)
    skills = sorted(job.skills, key=lambda js: (js.importance != "required", js.skill.name.lower()))
    return JobDetail(
        **_summary_fields(job, ctx), description=job.description, source_url=job.source_url,
        editable=job.created_by == user.id,
        skills=[JobSkillOut(name=js.skill.name, importance=js.importance, alt_group=js.alt_group,
                            have=js.skill.normalized_name in ctx.skill_keys) for js in skills],
    )


def search(db: Session, user: User, q: str | None, location: str | None, level: str | None,
           page: int) -> JobPage:
    stmt = _visible(user.id)
    if level in LEVELS:
        stmt = stmt.where(Job.experience_label == level)
    if location:
        stmt = stmt.where(Job.location.ilike(f"%{location.strip()[:100]}%"))
    q = (q or "").strip()[:200]
    if q and db.bind.dialect.name == "postgresql":
        query = func.websearch_to_tsquery("english", q)
        vector = literal_column("jobs.search_vector")
        stmt = stmt.where(vector.op("@@")(query)).order_by(func.ts_rank(vector, query).desc(), Job.created_at.desc())
    else:
        if q:  # SQLite (tests) fallback
            like = f"%{q}%"
            stmt = stmt.where(or_(Job.title.ilike(like), Job.company.ilike(like), Job.description.ilike(like)))
        stmt = stmt.order_by(Job.created_at.desc())

    page = max(1, page)
    rows = list(db.scalars(stmt.offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE + 1)))
    ctx = user_context(db, user)
    return JobPage(items=[JobSummary(**_summary_fields(j, ctx)) for j in rows[:PAGE_SIZE]],
                   page=page, has_more=len(rows) > PAGE_SIZE)
