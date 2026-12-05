"""Jobs: manual paste, skill extraction (LLM, once per job), search, fit labels (build step 4)."""
import hashlib
import json
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import Select, case, exists, func, literal_column, or_, select, text
from sqlalchemy.orm import Session, aliased

from app.models import Job, JobAnalysis, JobSkill, User
from app.schemas.job import ExtractedJob, FitOut, JobBasicsIn, SkillMatchResult, JobDetail, JobPage, JobSkillOut, JobSummary, ManualJobIn
from app.services import experience, fit, job_queue, job_url, llm, matching, skill_answers
from app.services.profile import get_or_create_skills, get_profile
from app.services.skills import clean_list, normalize

log = logging.getLogger("hireloop.jobs")
PAGE_SIZE = 20
# City filter: one choice matches every spelling used in job posts.
CITIES = {
    "bengaluru": ["bengaluru", "bangalore"], "hyderabad": ["hyderabad", "secunderabad"], "pune": ["pune"],
    "delhi-ncr": ["delhi", "noida", "gurgaon", "gurugram", "ghaziabad", "faridabad"],
    "mumbai": ["mumbai", "thane", "navi mumbai"], "chennai": ["chennai"], "kolkata": ["kolkata"],
    "ahmedabad": ["ahmedabad", "gandhinagar"], "kochi": ["kochi", "cochin", "trivandrum", "thiruvananthapuram"],
    "jaipur": ["jaipur"], "chandigarh": ["chandigarh", "mohali"], "coimbatore": ["coimbatore"],
    "remote": ["remote", "work from home", "wfh"],
}
LEVELS = ("fresher", "junior", "mid", "senior", "unknown")
ADZUNA_DAYS_BEHIND = 2  # Adzuna posts are previews: list them as if 2 days older than full posts


def _feed_order(db: Session):
    """Newest first, with Adzuna jobs ranked as if ADZUNA_DAYS_BEHIND days older."""
    when = func.coalesce(Job.posted_at, Job.created_at)
    if db.bind.dialect.name == "postgresql":
        older = when - text(f"interval '{ADZUNA_DAYS_BEHIND} days'")
    else:  # SQLite (tests)
        older = func.datetime(when, f"-{ADZUNA_DAYS_BEHIND} days")
        when = func.datetime(when)
    return case((Job.source == "adzuna", older), else_=when).desc()


def _not_duplicate_of_full_post():
    """Hide an Adzuna job when a company board lists the same job (same company and title)."""
    full = aliased(Job)
    return or_(Job.source != "adzuna", ~exists().where(
        full.source.not_in(("adzuna", "manual")), full.closed_at.is_(None),
        func.lower(full.company) == func.lower(Job.company), func.lower(full.title) == func.lower(Job.title)))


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
    if job.analysis_status == "ready":  # already read (e.g. by a tailoring that couldn't wait)
        return {"skipped": "already read"}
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


# ---- reading: skill matching and fit -----------------------------------------------------

@dataclass
class UserContext:
    user_id: uuid.UUID
    years: float | None
    profile: matching.MatchProfile
    declined: set[str]  # matching keys the user said no to: shown as gaps, never asked again


def user_context(db: Session, user: User) -> UserContext:
    p = get_profile(db, user)
    years = float(p.years_experience) if p.years_experience is not None else None
    confirmed, declined = skill_answers.load(db, user.id)
    return UserContext(user.id, years, matching.build_profile(p, confirmed), declined)


@dataclass
class SkillMatch:
    status: str  # have | ask | gap | checking
    evidence: str | None = None


def _analyses(db: Session, user_id: uuid.UUID, job_ids: list[uuid.UUID]) -> dict[uuid.UUID, JobAnalysis]:
    if not job_ids:
        return {}
    rows = db.scalars(select(JobAnalysis).where(JobAnalysis.user_id == user_id, JobAnalysis.job_id.in_(job_ids)))
    return {a.job_id: a for a in rows}


def _evaluate(db: Session, job: Job, ctx: UserContext, analysis: JobAnalysis | None,
              queue: bool) -> tuple[dict[uuid.UUID, SkillMatch], str]:
    """Match every job skill: rules first, then the cached AI result. With `queue`, start the AI
    for skills the rules couldn't place. Returns ({skill_id: SkillMatch}, matching state)."""
    current = analysis if analysis is not None and analysis.profile_hash == ctx.profile.digest else None
    ai = current.ai_matches if current is not None and current.status == "ready" else None
    out: dict[uuid.UUID, SkillMatch] = {}
    leftovers = []
    for js in job.skills:
        if ev := ctx.profile.find(js.skill.name):
            out[js.skill_id] = SkillMatch(matching.HAVE, ev.text())
        elif matching.key(js.skill.name) in ctx.declined:
            out[js.skill_id] = SkillMatch(matching.GAP, "You said you haven't used it")
        elif ai is not None:
            hit = ai.get(matching.key(js.skill.name)) or {}
            out[js.skill_id] = SkillMatch(hit.get("status", matching.GAP), hit.get("evidence"))
        else:
            leftovers.append(js.skill_id)

    if ai is not None or not leftovers:
        state = "ai" if ai is not None else "rules"
    elif current is not None and current.status == "failed":
        state = "ai_failed"
    elif current is not None or (queue and job.analysis_status == "ready"):
        if current is None:
            _start_analysis(db, job, ctx, analysis)
        state = "checking"
    else:
        state = "rules"
    for sid in leftovers:
        out[sid] = SkillMatch("checking" if state == "checking" else matching.GAP)
    return out, state


def _start_analysis(db: Session, job: Job, ctx: UserContext, analysis: JobAnalysis | None) -> None:
    if analysis is None:
        analysis = JobAnalysis(user_id=ctx.user_id, job_id=job.id)
        db.add(analysis)
    analysis.profile_hash, analysis.status, analysis.ai_matches = ctx.profile.digest, "pending", {}
    db.commit()
    job_queue.enqueue(db, "match_job", {"user_id": str(ctx.user_id), "job_id": str(job.id)}, user_id=ctx.user_id)


def match_task(payload: dict, db: Session) -> dict:
    """Worker handler: ask the LLM about the skills the rules couldn't place, for one user and job."""
    user = db.get(User, uuid.UUID(payload["user_id"]))
    job = db.get(Job, uuid.UUID(payload["job_id"]))
    if user is None or job is None:
        return {"skipped": "user or job deleted"}
    ctx = user_context(db, user)
    analysis = _analyses(db, user.id, [job.id]).get(job.id) or JobAnalysis(user_id=user.id, job_id=job.id)
    db.add(analysis)
    names = clean_list([js.skill.name for js in job.skills
                        if not ctx.profile.find(js.skill.name) and matching.key(js.skill.name) not in ctx.declined])
    result: dict[str, dict] = {}
    if names:
        text = json.dumps({"job_title": job.title, "skills_to_check": names, "profile": ctx.profile.payload},
                          ensure_ascii=False)
        try:
            out = llm.generate("match_skills", SkillMatchResult, text)
        except llm.LLMError as e:
            if e.retryable and not job_queue.is_last_attempt(payload):
                raise
            log.warning("match_job %s failed: %s", job.id, e)
            analysis.profile_hash, analysis.status = ctx.profile.digest, "failed"
            db.commit()
            return {"status": "failed"}
        wanted = {matching.key(n) for n in names}
        for r in out.results:
            k = matching.key(r.skill)
            if k in wanted and r.status in (matching.HAVE, matching.ASK, matching.GAP):
                evidence = (r.evidence or "").strip()[:200] or None
                result[k] = {"status": r.status, "evidence": evidence if r.status != matching.GAP else None}
    analysis.profile_hash, analysis.status, analysis.ai_matches = ctx.profile.digest, "ready", result
    db.commit()
    return {"status": "ready", "checked": len(names)}


def _visible(user_id: uuid.UUID) -> Select:
    return select(Job).where(or_(Job.source != "manual", Job.created_by == user_id))


def _fit(job: Job, ctx: UserContext, matches: dict[uuid.UUID, SkillMatch], state: str) -> FitOut | None:
    if job.analysis_status != "ready":
        return None
    groups: dict[object, list[tuple[str, str]]] = {}
    for js in sorted(job.skills, key=lambda x: x.skill.name.lower()):
        if js.importance == "required":
            status = matches[js.skill_id].status
            groups.setdefault(js.alt_group if js.alt_group is not None else js.skill_id, []).append(
                (js.skill.name, matching.GAP if status == "checking" else status))
    f = fit.compute(ctx.years, job.experience_min_years, list(groups.values()))
    if f.label == fit.UNKNOWN and job.source == "adzuna":  # Adzuna's API shares only the first 500 characters
        f.reasons = ["Adzuna only shares the start of this post. Open the original post to see what it asks for."]
    return FitOut(label=f.label, score=f.score, reasons=f.reasons, have=f.have, missing=f.missing, ask=f.ask, matching=state)


def _summary_fields(job: Job, ctx: UserContext, matches: dict, state: str) -> dict:
    return dict(
        id=str(job.id), source=job.source, title=job.title, company=job.company, location=job.location,
        experience_label=job.experience_label, experience_min_years=job.experience_min_years,
        experience_max_years=job.experience_max_years, fit_warning=job.fit_warning,
        analysis_status=job.analysis_status, created_at=job.created_at, posted_at=job.posted_at,
        fit=_fit(job, ctx, matches, state),
    )


def get_detail(db: Session, user: User, job_id: uuid.UUID) -> JobDetail | None:
    job = db.scalar(_visible(user.id).where(Job.id == job_id))
    if job is None:
        return None
    if job.analysis_status == "new":  # fetched job opened for the first time: read its skills now
        job.analysis_status = "pending"
        db.commit()
        job_queue.enqueue(db, "extract_job", {"job_id": str(job.id)}, user_id=user.id)
    ctx = user_context(db, user)
    matches, state = _evaluate(db, job, ctx, _analyses(db, user.id, [job.id]).get(job.id), queue=True)
    skills = sorted(job.skills, key=lambda js: (js.importance != "required", js.skill.name.lower()))
    from app.services.tailoring import profile_ats, recommended_pages  # tailoring imports this module
    prof = get_profile(db, user)
    ats_now = profile_ats(prof, job) if job.analysis_status == "ready" else None
    rec_pages, pages_reason = recommended_pages(job, prof.years_experience)
    return JobDetail(ats=ats_now, recommended_pages=rec_pages, pages_reason=pages_reason,
                     
        **_summary_fields(job, ctx, matches, state), description=job.description, source_url=job.source_url,
        editable=job.created_by == user.id, closed=job.closed_at is not None,
        skills=[JobSkillOut(name=js.skill.name, importance=js.importance, alt_group=js.alt_group,
                            have=matches[js.skill_id].status == matching.HAVE,
                            status=matches[js.skill_id].status, evidence=matches[js.skill_id].evidence)
                for js in skills],
    )


def match_score(db: Session, user: User, job: Job) -> int | None:
    """The job's match % for this user right now (rules + cached AI; never starts the AI)."""
    ctx = user_context(db, user)
    matches, state = _evaluate(db, job, ctx, _analyses(db, user.id, [job.id]).get(job.id), queue=False)
    f = _fit(job, ctx, matches, state)
    return f.score if f else None


def search(db: Session, user: User, q: str | None, location: str | None, level: str | None,
           page: int, source: str | None = None, internship: bool = False, city: str | None = None,
           posted_within: int | None = None) -> JobPage:
    stmt = _visible(user.id).where(Job.closed_at.is_(None))
    if source == "mine":
        stmt = stmt.where(Job.created_by == user.id)
    elif source == "feed":
        stmt = stmt.where(Job.created_by.is_(None))
    if level in LEVELS:
        stmt = stmt.where(Job.experience_label == level)
    if internship:  # whole words only: full-text stemming turns "internal" into "intern"
        if db.bind.dialect.name == "postgresql":
            stmt = stmt.where(Job.title.op("~*")(r"\m(intern|interns|internship|internships)\M"))
        else:
            stmt = stmt.where(Job.title.ilike("%intern%"))
    if location:
        stmt = stmt.where(Job.location.ilike(f"%{location.strip()[:100]}%"))
    if city in CITIES:
        stmt = stmt.where(or_(*[Job.location.ilike(f"%{name}%") for name in CITIES[city]]))
    if posted_within:
        since = datetime.now(timezone.utc) - timedelta(days=posted_within)
        stmt = stmt.where(func.coalesce(Job.posted_at, Job.created_at) >= since)
    q = (q or "").strip()[:200]
    stmt = stmt.where(_not_duplicate_of_full_post())
    newest = _feed_order(db)
    if q and db.bind.dialect.name == "postgresql":
        query = func.websearch_to_tsquery("english", q)
        vector = literal_column("jobs.search_vector")
        stmt = stmt.where(vector.op("@@")(query)).order_by(func.ts_rank(vector, query).desc(), newest)
    else:
        if q:  # SQLite (tests) fallback
            like = f"%{q}%"
            stmt = stmt.where(or_(Job.title.ilike(like), Job.company.ilike(like), Job.description.ilike(like)))
        stmt = stmt.order_by(newest)

    page = max(1, page)
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = list(db.scalars(stmt.offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE + 1)))
    has_more = len(rows) > PAGE_SIZE
    rows = rows[:PAGE_SIZE]
    ctx = user_context(db, user)
    cached = _analyses(db, user.id, [j.id for j in rows])
    items = []
    for j in rows:  # the list never starts the AI (rate limits); opening a job does
        matches, state = _evaluate(db, j, ctx, cached.get(j.id), queue=False)
        items.append(JobSummary(**_summary_fields(j, ctx, matches, state)))
    return JobPage(items=items, page=page, has_more=has_more, total=total,
                   pages=max(1, -(-total // PAGE_SIZE)))
