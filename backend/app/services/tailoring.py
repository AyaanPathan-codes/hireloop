"""Tailored resumes (build step 6): profile + job -> AI-ranked, reworded bullets -> resume_engine PDF.

Core rules enforced here, not only in the prompt:
- rule 2 (no invented experience): the AI's rewrite of a bullet is used only if it adds no number and no
  job skill that the user doesn't have (profile skills + confirmed user_skills). Otherwise the original stays.
  Entries, dates and links come from the profile, never from the AI. Skill rows only list the user's skills.
- rule 6 (free plan): FREE_TAILORS per calendar month, counted on the server under a row lock.
"""
import copy
import difflib
import unicodedata
import json
import logging
import re
import uuid
from datetime import date, datetime, timedelta, timezone

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import Job, TailoredResume, User, UserSkill
from app.schemas.profile import ProfileOut
from app.services import ats, job_queue, llm, matching, storage
from app.services.jobs import _visible
from app.services.profile import get_profile
from app.services.resume_engine import engine

log = logging.getLogger("hireloop.tailoring")
REBUILD_FREE_HOURS = 24
PINNED = 1000  # priority for bullets the user put back: cut last
JD_CHARS = 6000


# ---- AI output ---------------------------------------------------------------------------------

class TailorBullet(BaseModel):
    id: str
    priority: int = Field(default=50, ge=0, le=100)
    change: str = "none"  # job_words | result_first | job_focus_first | stronger_verb | none
    text: str | None = None  # None: the original is kept


class TailorSkillGroup(BaseModel):
    label: str
    items: list[str] = []


class TailorResult(BaseModel):
    summary: str | None = None
    bullets: list[TailorBullet] = []
    skill_groups: list[TailorSkillGroup] = []


# ---- quota ---------------------------------------------------------------------------------------

def _month_start() -> datetime:
    return datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def used_this_month(db: Session, user_id: uuid.UUID) -> int:
    """Failed builds don't count: the user got nothing."""
    return db.scalar(select(func.count()).select_from(TailoredResume).where(
        TailoredResume.user_id == user_id, TailoredResume.created_at >= _month_start(),
        TailoredResume.status != "failed")) or 0


def quota(db: Session, user_id: uuid.UUID) -> dict:
    limit = get_settings().free_tailors_per_month
    used = used_this_month(db, user_id)
    return {"used": used, "limit": limit, "left": max(0, limit - used)}


# ---- profile -> engine format --------------------------------------------------------------------

def _month(d: date | None) -> str:
    return d.strftime("%b %Y") if d else ""


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text or ""))


def _plain(text: str) -> str:
    return (text or "").replace("**", "")


def source_bullets(p: ProfileOut) -> dict[str, tuple[str, str]]:
    """{bullet id: (entry name, original text)} for every experience and project bullet."""
    out = {}
    for i, x in enumerate(p.experiences):
        for j, b in enumerate(x.bullets):
            out[f"e{i}.{j}"] = (x.role, b.text)
    for i, pr in enumerate(p.projects):
        for j, b in enumerate(pr.bullets):
            out[f"p{i}.{j}"] = (pr.name, b.text)
    return out


_ODD_SPACES = str.maketrans({"\u202f": " ", "\u00a0": " ", "\u2009": " ", "\u2011": "-", "\u2010": "-"})


def _same_words(text: str) -> list[str]:
    """Words of a bullet for comparing: no bold marks, odd spaces, case or end punctuation."""
    t = unicodedata.normalize("NFKC", text.replace("**", "")).translate(_ODD_SPACES).lower()
    return re.findall(r"[a-z0-9+#%./-]+", t.rstrip(". "))


def word_diff(before: str, after: str) -> list[list[str]]:
    """[[op, text]] with op "=", "-" or "+", word by word, for showing a rewrite."""
    a = unicodedata.normalize("NFKC", before.replace("**", "")).translate(_ODD_SPACES).split()
    b = unicodedata.normalize("NFKC", after.replace("**", "")).translate(_ODD_SPACES).split()
    out: list[list[str]] = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=[w.lower() for w in a], b=[w.lower() for w in b],
                                                      autojunk=False).get_opcodes():
        if op == "equal":
            out.append(["=", " ".join(b[j1:j2])])
        else:
            if i2 > i1:
                out.append(["-", " ".join(a[i1:i2])])
            if j2 > j1:
                out.append(["+", " ".join(b[j1:j2])])
    return out


def safe_rewrite(original: str, rewrite: str | None, foreign_skills: set[str], keep_numbers: bool = True) -> str:
    """Core rule 2: keep the rewrite only if it adds no number and no skill the user doesn't have.
    Also keep the original when the rewrite is not a real change (only spacing, case, bold or punctuation)
    or only drops words: that is not tailoring and loses detail."""
    new = (rewrite or "").strip().translate(_ODD_SPACES)
    if not new or len(new) > 400 or new.count("**") % 2:
        return original
    old_w, new_w = _same_words(original), _same_words(new)
    if old_w == new_w or not (set(new_w) - set(old_w)):
        return original
    numbers, before = _numbers(_plain(new)), _numbers(original)
    if not numbers <= before or (keep_numbers and numbers != before):  # no new number; bullets lose none
        return original
    added = matching._ngrams(_plain(new)) - matching._ngrams(original)
    if added & foreign_skills:
        return original
    if _new_claims(original, new):
        return original
    return new


# A rewrite may move a result to the front, but not claim one the bullet doesn't make:
# "Implemented a Razorpay workflow" must not become "Reduced payment time by implementing ...".
_CLAIMS = {
    "less": ("reduc", "cut", "lower", "decreas", "minimi", "shrank", "shrunk", "trimm", "slash"),
    "more": ("improv", "increas", "boost", "rais", "enhanc", "grew", "grow", "doubl", "tripl", "maximi"),
    "speed": ("faster", "speed", "sped", "quick", "latenc", "time", "throughput", "performan", "efficien"),
}


def _claim_kinds(text: str) -> set[str]:
    words = re.findall(r"[a-z]+", text.lower())
    return {kind for kind, stems in _CLAIMS.items() for w in words if w.startswith(stems)}


def _new_claims(original: str, new: str) -> set[str]:
    """Kinds of claim (less / more / speed) the rewrite makes that the original doesn't."""
    before = _claim_kinds(original)
    added = _claim_kinds(_plain(new)) - before
    if before & {"less", "more"}:  # it already states a result: "improved time to 30 ms" = "cut time to 30 ms"
        added -= {"less", "more"}
    return added


_VERSION = re.compile(r"\d[\d.x+]*$")


def base_key(name: str) -> str:
    """Matching key without a trailing version: "Java 17+" and "Java" -> "java", "Python 3" -> "python"."""
    k = matching.key(name)
    return _VERSION.sub("", k) or k


# Trailing words that don't change which skill it is: "JWT Authentication" is "JWT" for an ATS.
_GENERIC = {"architecture", "authentication", "methodology", "methodologies", "framework", "frameworks",
            "principles", "concepts", "development", "programming", "language"}


def _core(name: str) -> str:
    words = re.findall(r"[a-z0-9+#.]+", name.lower())
    while len(words) > 1 and words[-1] in _GENERIC:
        words.pop()
    return matching.key(" ".join(words))


def _forms(name: str) -> set[str]:
    """Every matching key a skill name stands for: itself, without version, without generic words,
    and each side of "JPA/Hibernate"."""
    out = {matching.key(name), base_key(name), _core(name)}
    parts = [x for x in re.split(r"\s*/\s*", name) if x.strip()]
    if len(parts) > 1:
        for x in parts:
            out |= {matching.key(x), base_key(x), _core(x)}
    return {k for k in out if k}


def _job_name(members: list[str], job_skills: list[str]) -> str | None:
    """The job's spelling for one of the user's skills, if the job names the same skill."""
    keys = {matching.key(m) for m in members}
    for j in job_skills:  # exact first
        if matching.key(j) in keys:
            return j
    forms = set().union(*(_forms(m) for m in members))
    for j in job_skills:
        if _forms(j) & forms:
            return j
    return None


def display_skills(own: list[str], job_skills: list[str]) -> tuple[list[str], dict[str, str]]:
    """One name per skill for the resume, in the job's own spelling when it names that skill (ATS match):
    the user's "Java" + "Java 17+" become one entry, "Java 17+" if the job says so, else "Java";
    "Micro Services Architecture" becomes "Microservices" when the job says that.
    Returns (names in order, {key or base key of any spelling: name to show})."""
    groups: dict[str, list[str]] = {}
    for s in own:
        groups.setdefault(base_key(s), []).append(s)
    names, lookup = [], {}
    for b, members in groups.items():
        shown = _job_name(members, list(job_skills)) or min(
            members, key=lambda m: (bool(_VERSION.search(matching.key(m))), len(m)))
        if shown not in names:
            names.append(shown)
        for m in members + [shown]:
            lookup[matching.key(m)] = shown
        lookup[b] = shown
    return names, lookup


def implied_job_skills(own: list[str], job_skills: list[str], lookup: dict[str, str]) -> list[tuple[str, str]]:
    """Job skills the user has through another skill (Redis -> NoSQL, Spring Boot -> Spring), not yet on the
    resume under any name: [(job's name, the user's skill that implies it)]. Not invented (core rule 2)."""
    out = []
    for j in job_skills:
        if any(f in lookup for f in _forms(j)):
            continue
        k = matching.key(j)
        src = next((s for s in own if k in matching.implied(matching.key(s))), None)
        if src:
            out.append((j, src))
            lookup[k] = j
    return out


def engine_profile(p: ProfileOut, ai: TailorResult | None, pinned: set[str],
                   allowed_skills: list[str], foreign_skills: set[str],
                   job_skills: list[str] = (), changes: dict | None = None) -> tuple[dict, dict[str, str]]:
    """The resume_engine JSON for this profile, with the AI's priorities and rewrites applied safely.
    Returns (profile, {text on the resume: original text}) so cuts can be traced back."""
    by_id = {b.id: b for b in (ai.bullets if ai else [])}
    shown_to_original: dict[str, str] = {}

    def bullets(prefix: str, items) -> list[dict]:
        out = []
        for j, b in enumerate(items):
            hit = by_id.get(f"{prefix}.{j}")
            text = safe_rewrite(b.text, hit.text, foreign_skills) if hit else b.text
            prio = PINNED if b.text in pinned else (hit.priority if hit else b.priority)
            shown_to_original[text] = b.text
            out.append({"text": text, "priority": prio})
        return out

    links = [{"label": l.label, "url": l.url} for l in p.links]
    header = {"name": p.full_name or "", "headline": p.headline or "", "location": p.location or "",
              "phone": p.phone or "", "email": p.email or "", "links": links}

    summary = p.summary
    if summary and ai and ai.summary:
        summary = safe_rewrite(summary, ai.summary, foreign_skills, keep_numbers=False)

    # Skill rows: the AI's grouping, filtered to the user's own skills; anything it left out goes last.
    names, lookup = display_skills(list(allowed_skills), list(job_skills))
    added = implied_job_skills(list(allowed_skills), list(job_skills), lookup)
    rows, placed = [], set()
    for g in (ai.skill_groups if ai else [])[:5]:
        items = []
        for name in g.items:
            shown = lookup.get(matching.key(name)) or lookup.get(base_key(name))
            if shown and shown not in placed:
                items.append(shown)
                placed.add(shown)
        if items and g.label.strip():
            rows.append({"label": g.label.strip()[:40], "items": items})
    rest = [s for s in names if s not in placed]
    if rest:
        rows.append({"label": "Other" if rows else "Skills", "items": rest})
    for name, src in added:  # next to the skill that implies it
        shown_src = lookup.get(matching.key(src))
        row = next((r for r in rows if shown_src in r["items"]), None)
        if row is None:
            row = {"label": "Skills", "items": []}
            rows.append(row)
        at = row["items"].index(shown_src) + 1 if shown_src in row["items"] else len(row["items"])
        row["items"].insert(at, name)
    if changes is not None:
        pairs = sorted({(s, lookup[matching.key(s)]) for s in allowed_skills
                        if lookup.get(matching.key(s), s) != s})
        changes["renamed"] = [{"from": a, "to": b} for a, b in pairs]
        changes["added"] = [{"skill": n, "because": src} for n, src in added]
        changes["summary"] = bool(summary and p.summary and summary != p.summary)

    extras = [f"{c.name}" + (f" ({c.issuer})" if c.issuer else "") for c in p.certifications]
    extras += [a.title + (f": {a.description}" if a.description else "") for a in p.achievements]
    extras += [f"{x.role}, {x.organization}" + (f": {x.description}" if x.description else "") for x in p.positions]

    profile = {
        "header": header,
        "summary": summary or "",
        "skills": rows,
        "experience": [{"role": x.role, "company": x.company, "location": x.location or "",
                        "start": _month(x.start_date), "end": _month(x.end_date) or "Present",
                        "bullets": bullets(f"e{i}", x.bullets)} for i, x in enumerate(p.experiences)],
        "projects": [{"name": pr.name,
                      "tech": [pr.description] if pr.description and len(pr.description) <= 120 else [],
                      "links": [{"label": l.label, "url": l.url} for l in pr.links],
                      "bullets": bullets(f"p{i}", pr.bullets)} for i, pr in enumerate(p.projects)],
        "education": [{"degree": e.degree, "institution": e.institution, "score": e.score or "",
                       "end": _month(e.end_date)} for e in p.education],
        "achievements": extras,
        # India default (CLAUDE.md 13b): freshers lead with education; experienced people with experience.
        "section_order": (["summary", "education", "skills", "experience", "projects", "achievements"]
                          if (p.years_experience or 0) < 1 else
                          ["summary", "skills", "experience", "projects", "education", "achievements"]),
    }
    return profile, shown_to_original


def recommended_pages(job: Job, years: float | None) -> tuple[int, str]:
    """Suggested resume length: 2 pages for mid or senior roles (or jobs asking 3+ years) and for people with
    2+ years of experience; otherwise 1 page, the norm for freshers and juniors in India."""
    years = float(years or 0)
    if job.experience_label in ("mid", "senior"):
        return 2, f"Recommended for {job.experience_label}-level roles."
    if (job.experience_min_years or 0) >= 3:
        return 2, f"Recommended: this job asks for {job.experience_min_years:g}+ years."
    if years >= 2:
        return 2, f"Recommended: you have {years:g}+ years of experience."
    return 1, "Recommended for freshers and junior roles: recruiters read one page."


def job_terms(job: Job) -> ats.JobTerms:
    return ats.JobTerms(required=[js.skill.name for js in job.skills if js.importance == "required"],
                        nice=[js.skill.name for js in job.skills if js.importance != "required"])


def profile_ats(p: ProfileOut, job: Job | None) -> dict:
    """ATS score of the user's profile as it is (no tailoring) for this job, or in general: the "before"."""
    prof, _ = engine_profile(p, None, set(), p.skills, set())
    text, bullets = ats.engine_text(prof)
    return ats.to_dict(ats.score(text, job_terms(job) if job else None, bullets))


def missing_required(p: ProfileOut) -> list[dict]:
    """Prompts that block building (name, email, phone, dates), from the engine's own check."""
    prof, _ = engine_profile(p, None, set(), p.skills, set())
    return [{"field": m.field, "message": m.message} for m in engine.find_missing_info(prof) if m.required]


# ---- requests ------------------------------------------------------------------------------------

def _get_job(db: Session, user: User, job_id: uuid.UUID, allow_pending: bool = False) -> Job:
    job = db.scalar(_visible(user.id).where(Job.id == job_id))
    if job is None:
        raise AppError("NOT_FOUND", "Job not found.", 404)
    if allow_pending and job.analysis_status in ("new", "pending"):
        return job  # build_task reads it first
    if job.analysis_status != "ready":
        raise AppError("JOB_NOT_READY", "We're still reading this job. Try again in a few seconds.", 409)
    return job


def _check_profile(db: Session, user: User) -> None:
    missing = missing_required(get_profile(db, user))
    if missing:
        raise AppError("PROFILE_INCOMPLETE", "Add the missing details to your profile first.", 422,
                       {"missing": missing})


def _take_quota(db: Session, user: User) -> None:
    """Core rule 6, on the server: lock the user row so two requests can't both take the last one."""
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    q = quota(db, user.id)
    if q["left"] <= 0:
        db.rollback()
        raise AppError("QUOTA_EXCEEDED",
                       f"You've used your {q['limit']} free tailored resumes this month. Credit packs are coming soon.",
                       402, q)


def sources(db: Session, user: User) -> list[dict]:
    """Resumes the user can tailor from besides the profile: imported ones and earlier uploads, newest first,
    one per file name."""
    from app.models import Resume
    out = []
    for r in db.scalars(select(Resume).where(Resume.user_id == user.id, Resume.status == "ready")
                        .order_by(Resume.created_at.desc()).limit(30)):
        out.append({"id": f"resume:{r.id}", "name": r.filename or "Imported resume", "created_at": r.created_at})
    for tr in db.scalars(select(TailoredResume).where(TailoredResume.user_id == user.id)
                         .order_by(TailoredResume.created_at.desc()).limit(50)):  # deleted ones too: the upload is kept
        lj = tr.layout_json or {}
        if lj.get("source") == "upload" and lj.get("upload_path"):
            out.append({"id": f"upload:{tr.id}", "name": lj.get("filename") or "Uploaded resume",
                        "created_at": tr.created_at})
    out.sort(key=lambda x: x["created_at"], reverse=True)
    seen, uniq = set(), []
    for x in out:
        if x["name"] not in seen:
            seen.add(x["name"])
            uniq.append(x)
    return uniq


def _source_layout(db: Session, user: User, source: str) -> dict:
    """layout_json for tailoring from an earlier file; reuses what was already read, so no AI call."""
    from app.models import Resume
    kind, _, raw = source.partition(":")
    try:
        sid = uuid.UUID(raw)
    except ValueError:
        raise AppError("NOT_FOUND", "Resume not found.", 404)
    if kind == "resume":
        r = db.get(Resume, sid)
        if r is None or r.user_id != user.id or r.status != "ready":
            raise AppError("NOT_FOUND", "Resume not found.", 404)
        out = {"upload_path": r.original_file_path, "filename": r.filename or "Imported resume"}
        if r.parsed_json:
            out["parsed"] = r.parsed_json
        return out
    if kind == "upload":
        tr = db.get(TailoredResume, sid)
        lj = (tr.layout_json or {}) if tr is not None and tr.user_id == user.id else {}
        if lj.get("source") != "upload":
            raise AppError("NOT_FOUND", "Resume not found.", 404)
        return {k: lj[k] for k in ("upload_path", "filename", "parsed") if k in lj}
    raise AppError("NOT_FOUND", "Resume not found.", 404)


_SOURCE_KEYS = ("source", "upload_path", "filename", "parsed")


def create(db: Session, user: User, job_id: uuid.UUID | None, pages: int, template: str = "classic",
           source: str | None = None, upload: tuple[bytes, str] | None = None, carry: dict | None = None,
           allow_pending: bool = False) -> TailoredResume:
    """Start a tailored resume. job_id None: a general ATS-friendly resume. Source: the profile (default),
    an earlier file (source="resume:<id>" | "upload:<id>"), a new file (upload=(bytes, name)), or the source
    of a resume being redone (carry). Files are used for this resume only; the profile is not changed."""
    from app.services import resumes
    from app.services.resume_text import detect_kind

    kind = None
    if upload is not None:
        if len(upload[0]) > resumes.MAX_UPLOAD_BYTES:
            raise AppError("INVALID_UPLOAD", "File is larger than 5 MB.", 400)
        kind = detect_kind(upload[0], upload[1] or "")
        if kind is None:
            raise AppError("INVALID_UPLOAD", "Upload a PDF or DOCX file.", 400)
    job = _get_job(db, user, job_id, allow_pending) if job_id else None
    layout = {"pinned": []}
    if carry and carry.get("source") == "upload":
        layout |= {k: carry[k] for k in _SOURCE_KEYS if k in carry}
    elif source:
        layout |= {"source": "upload", **_source_layout(db, user, source)}
    elif upload is None:
        _check_profile(db, user)
    _take_quota(db, user)
    tr = TailoredResume(user_id=user.id, job_id=job.id if job else None, pages=pages, template=template,
                        status="building", layout_json=layout)
    db.add(tr)
    db.flush()
    if upload is not None:
        path = f"{user.id}/tailored/{tr.id}.source.{kind}"  # never the user's file name
        storage.save(path, upload[0], resumes.CONTENT_TYPES[kind])
        tr.layout_json = {**layout, "source": "upload", "upload_path": path, "filename": (upload[1] or "")[-120:]}
    job_queue.enqueue(db, "build_resume", {"id": str(tr.id)}, user_id=user.id)
    db.commit()
    return tr


def create_from_upload(db: Session, user: User, job_id: uuid.UUID, pages: int, data: bytes,
                       filename: str) -> TailoredResume:
    """Tailor from an uploaded resume, for this job only: the profile is not changed."""
    return create(db, user, job_id, pages, upload=(data, filename))


def _upload_profile(db: Session, user: User, tr: TailoredResume, payload: dict) -> ProfileOut:
    """The uploaded resume as a profile. Read once (cached in layout_json), so rebuilds don't call the AI again.
    Missing basics (name, phone, links) come from the saved profile; skills are the resume's own plus the
    ones the user confirmed (core rule 2)."""
    from app.schemas.resume import ParsedResume
    from app.services import resumes
    from app.services.resume_text import extract_text

    lj = dict(tr.layout_json or {})
    if "parsed" not in lj:
        data = storage.read(lj["upload_path"])
        parsed = llm.generate("parse_resume", ParsedResume, extract_text(data, lj["upload_path"].rsplit(".", 1)[-1]))
        tr.layout_json = lj = {**lj, "parsed": parsed.model_dump()}
        db.commit()
    current = get_profile(db, user)
    confirmed = [us.skill.name for us in db.scalars(select(UserSkill).where(
        UserSkill.user_id == user.id, UserSkill.source == "confirmed"))]
    current = current.model_copy(update={"skills": confirmed})
    data = resumes.to_profile_data(ParsedResume.model_validate(lj["parsed"]), current)
    return ProfileOut(**data.model_dump(), email=user.email)


def get_own(db: Session, user: User, tr_id: uuid.UUID) -> TailoredResume:
    tr = db.scalar(select(TailoredResume).where(TailoredResume.id == tr_id, TailoredResume.user_id == user.id,
                                                TailoredResume.deleted_at.is_(None)))
    if tr is None:
        raise AppError("NOT_FOUND", "Tailored resume not found.", 404)
    return tr


def free_until(tr: TailoredResume) -> datetime:
    created = tr.created_at if tr.created_at.tzinfo else tr.created_at.replace(tzinfo=timezone.utc)
    return created + timedelta(hours=REBUILD_FREE_HOURS)


def rebuild(db: Session, user: User, tr_id: uuid.UUID, pages: int | None, restore: list[str]) -> TailoredResume:
    """Same tailored resume within 24 hours: free. Later, a new one is started (counts against the quota)."""
    tr = get_own(db, user, tr_id)
    if tr.status == "building":
        raise AppError("BUSY", "This resume is still being built.", 409)
    layout = dict(tr.layout_json or {})
    cut = {c["original"] for c in layout.get("cut", [])}
    pinned = list(dict.fromkeys([*layout.get("pinned", []), *[t for t in restore if t in cut]]))
    if datetime.now(timezone.utc) >= free_until(tr):
        new = create(db, user, tr.job_id, pages or tr.pages, tr.template, carry=layout)
        new.layout_json = {**new.layout_json, "pinned": pinned}
        db.commit()
        return new
    if layout.get("source") != "upload":
        _check_profile(db, user)
    tr.pages = pages or tr.pages
    tr.status, tr.error, tr.layout_json = "building", None, {**layout, "pinned": pinned}
    job_queue.enqueue(db, "build_resume", {"id": str(tr.id)}, user_id=user.id)
    db.commit()
    return tr


def list_own(db: Session, user: User, job_id: uuid.UUID | None) -> list[TailoredResume]:
    stmt = select(TailoredResume).where(TailoredResume.user_id == user.id, TailoredResume.deleted_at.is_(None))
    if job_id:
        stmt = stmt.where(TailoredResume.job_id == job_id)
    return list(db.scalars(stmt.order_by(TailoredResume.created_at.desc()).limit(50)))


def _save_files(db: Session, tr: TailoredResume, pdf: bytes, tex: str) -> None:
    """Cache the generated files for a short time (they are not kept: see cleanup_files)."""
    base = f"{tr.user_id}/tailored/{tr.id}"
    storage.save(f"{base}.pdf", pdf, "application/pdf")
    storage.save(f"{base}.tex", tex.encode("utf-8"), "application/x-tex")
    tr.pdf_path, tr.tex_path = f"{base}.pdf", f"{base}.tex"
    tr.files_until = datetime.now(timezone.utc) + timedelta(hours=get_settings().generated_files_hours)


def _ensure_files(db: Session, tr: TailoredResume) -> None:
    """Files gone (deleted after a while): rebuild them from the saved content. Same result, no AI call."""
    if tr.pdf_path and tr.tex_path:
        tr.files_until = datetime.now(timezone.utc) + timedelta(hours=get_settings().generated_files_hours)
        db.commit()
        return
    content = (tr.layout_json or {}).get("content")
    if not content:
        raise AppError("EXPIRED", "This resume was made before we stopped keeping files. Make it again.", 410)
    _latex_on_path()
    try:
        result = engine.build_resume(copy.deepcopy(content), max_pages=tr.pages, template=tr.template)
    except (engine.CompileError, FileNotFoundError):
        raise AppError("BUILD_FAILED", "We couldn't build the PDF. Try again in a moment.", 503)
    _save_files(db, tr, result.pdf, result.tex)
    db.commit()


def cleanup_files(db: Session, now: datetime | None = None) -> int:
    """Delete generated PDFs/.tex past files_until. The record (content, scores, changes) stays."""
    now = now or datetime.now(timezone.utc)
    from sqlalchemy import and_, or_
    rows = list(db.scalars(select(TailoredResume).where(or_(
        TailoredResume.files_until < now,
        and_(TailoredResume.files_until.is_(None), TailoredResume.pdf_path.is_not(None)),  # made before the cache
    )).limit(200)))
    for tr in rows:
        storage.delete([tr.pdf_path, tr.tex_path])
        tr.pdf_path = tr.tex_path = tr.files_until = None
    db.commit()
    return len(rows)


def delete(db: Session, user: User, tr_id: uuid.UUID) -> None:
    """The user deletes a generated resume: files and content go; an uploaded source file is kept.
    Still counts towards this month's free resumes (otherwise deleting would give them back)."""
    tr = get_own(db, user, tr_id)
    if tr.status == "building":
        raise AppError("BUSY", "This resume is still being built. Delete it when it's done.", 409)
    storage.delete([tr.pdf_path, tr.tex_path])
    lj = tr.layout_json or {}
    tr.layout_json = {k: lj[k] for k in _SOURCE_KEYS if k in lj}  # the upload stays reusable
    tr.pdf_path = tr.tex_path = tr.files_until = None
    tr.deleted_at = datetime.now(timezone.utc)
    db.commit()


def download_url(db: Session, user: User, tr_id: uuid.UUID, fmt: str, api_base: str, inline: bool) -> str:
    tr = get_own(db, user, tr_id)
    if tr.status != "ready":
        raise AppError("NOT_READY", "This resume isn't ready yet.", 409)
    _ensure_files(db, tr)
    path = tr.pdf_path if fmt == "pdf" else tr.tex_path
    job = db.get(Job, tr.job_id) if tr.job_id else None
    name = "_".join(re.findall(r"[A-Za-z0-9]+", f"{user.full_name or 'Resume'} {job.company if job else ''}"))
    return storage.signed_url(path, f"{name or 'Resume'}_Resume.{fmt}", api_base, download=not inline)


# ---- worker --------------------------------------------------------------------------------------

def _ai_tailor(job: Job, p: ProfileOut, payload: dict) -> TailorResult | None:
    """None when the AI is unavailable on the last attempt: the resume is built from the profile as is."""
    ids = source_bullets(p)
    if not ids and not p.summary:
        return None
    general = {"title": p.headline or "the role in the resume's headline", "company": None, "skills": [],
               "description": "No specific job. Make this resume clear and ATS-friendly for the role above: "
                              "standard names for each skill, strong action verbs, the most impressive bullets "
                              "first."}
    text = {
        "job": general if job is None else
        {"title": job.title, "company": job.company, "description": (job.description or "")[:JD_CHARS],
         "skills": [js.skill.name for js in job.skills]},
        "resume": {"summary": p.summary, "skills": p.skills,
                   "bullets": [{"id": k, "entry": v[0], "text": v[1]} for k, v in ids.items()]},
    }
    try:
        return llm.generate("tailor_resume", TailorResult, json.dumps(text, ensure_ascii=False))
    except llm.LLMError as e:
        if e.retryable and not job_queue.is_last_attempt(payload):
            raise
        log.warning("tailor_resume AI failed for %s: %s", job.id if job else "general", e)
        return None


def _latex_on_path() -> None:
    import os
    folder = get_settings().latex_bin_dir
    if folder and folder not in os.environ.get("PATH", "").split(os.pathsep):
        os.environ["PATH"] = folder + os.pathsep + os.environ.get("PATH", "")


def result_profile(prof: dict, removed: list[str]) -> dict:
    """The engine profile minus the bullets it cut: what is really on the PDF."""
    out = copy.deepcopy(prof)
    gone = set(removed)
    for sec, name in (("experience", "role"), ("projects", "name")):
        for e in out.get(sec, []):
            e["bullets"] = [b for b in e["bullets"] if f"{e[name]}: {b['text']}" not in gone]
    return out


def build_task(payload: dict, db: Session) -> dict:
    tr = db.get(TailoredResume, uuid.UUID(payload["id"]))
    if tr is None or tr.status != "building":
        return {"skipped": True}
    user = db.get(User, tr.user_id)
    job = db.get(Job, tr.job_id) if tr.job_id else None
    if user is None or (tr.job_id and job is None):
        tr.status, tr.error = "failed", "The job was removed."
        db.commit()
        return {"status": "failed"}
    if job is not None and job.analysis_status != "ready":  # pasted just now: read it first
        if job.analysis_status in ("new", "pending"):
            from app.services import jobs as jobs_svc
            jobs_svc.extract_task({**payload, "job_id": str(job.id)}, db)  # re-raises to retry when busy
            db.refresh(job)
        if job.analysis_status != "ready":
            tr.status, tr.error = "failed", "We couldn't read the job description. Check it and try again."
            db.commit()
            return {"status": "failed"}
    job_skills = [js.skill.name for js in job.skills] if job else []

    if (tr.layout_json or {}).get("source") == "upload":
        from app.services.resume_text import UnreadableResume
        try:
            p = _upload_profile(db, user, tr, payload)
        except UnreadableResume as e:
            tr.status, tr.error = "failed", str(e)
            db.commit()
            return {"status": "failed"}
        except llm.LLMError as e:
            if e.retryable and not job_queue.is_last_attempt(payload):
                raise
            tr.status, tr.error = "failed", "We couldn't read this resume. Try again, or use your profile."
            db.commit()
            return {"status": "failed"}
        missing = missing_required(p)
        if missing:
            tr.status = "failed"
            tr.error = "Your resume and profile are missing: " + " ".join(m["message"] for m in missing)
            db.commit()
            return {"status": "failed"}
    else:
        p = get_profile(db, user)
    ctx_allowed = p.skills  # profile skills, confirmed answers included; declined never
    # Job skills the user doesn't have, under any of the names the skills section uses for theirs
    # ("Microservices" is their "Micro Services Architecture"), or through another skill (PostgreSQL -> SQL).
    have_forms = set().union(*(_forms(s) for s in ctx_allowed)) if ctx_allowed else set()
    implied = set().union(*(matching.implied(matching.key(s)) for s in ctx_allowed)) if ctx_allowed else set()
    foreign = {matching.key(j) for j in job_skills if not (_forms(j) & have_forms)} - implied

    _latex_on_path()
    ai = _ai_tailor(job, p, payload)
    layout = dict(tr.layout_json or {})
    pinned = set(layout.get("pinned", []))
    changes: dict = {}
    prof, shown = engine_profile(p, ai, pinned, ctx_allowed, foreign, job_skills, changes)
    changes["rewrites"] = [{"before": o, "after": t, "diff": word_diff(o, t)} for t, o in shown.items() if t != o]
    names = {**{b["text"]: x["role"] for x in prof["experience"] for b in x["bullets"]},
             **{b["text"]: x["name"] for x in prof["projects"] for b in x["bullets"]}}
    try:
        result = engine.build_resume(copy.deepcopy(prof), max_pages=tr.pages, template=tr.template)
    except (engine.CompileError, FileNotFoundError) as e:  # FileNotFoundError: pdflatex isn't installed
        log.warning("build_resume %s: LaTeX failed: %s", tr.id, (str(e).splitlines() or [""])[-1][:200])
        tr.status, tr.error = "failed", "We couldn't build the PDF. Try again, or contact us if it keeps failing."
        db.commit()
        return {"status": "failed"}

    cut = []
    for c in result.removed:  # "Entry name: bullet text" from the engine
        for text, entry in names.items():
            if c == f"{entry}: {text}":
                cut.append({"entry": entry, "text": text, "original": shown.get(text, text)})
                break
    _save_files(db, tr, result.pdf, result.tex)
    rewritten = sum(1 for t, o in shown.items() if t != o)
    after_text, after_bullets = ats.engine_text(result_profile(prof, result.removed))
    ats_after = ats.to_dict(ats.score(after_text, job_terms(job) if job else None, after_bullets))
    ats_before = profile_ats(p, job)
    tr.status, tr.error = "ready", None
    tr.layout_json = {**layout, "pinned": sorted(pinned), "cut": cut, "pages": result.pages, "fits": result.fits,
                      "warning": result.warning, "tailored": ai is not None, "rewritten": rewritten,
                      "ats_before": ats_before, "ats_after": ats_after, "changes": changes,
                      "content": prof}  # what the PDF is built from: files are rebuilt from it, not kept
    db.commit()
    return {"status": "ready", "pages": result.pages, "cut": len(cut)}
