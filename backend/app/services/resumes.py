"""Resume upload -> background parse -> user review -> apply to profile (build step 3)."""
import re
import uuid
from datetime import date

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Resume, User
from app.schemas.profile import ProfileData, ProfileOut
from app.schemas.resume import ParsedResume, ResumeOut
from app.services import job_queue, llm, storage
from app.services import profile as profile_svc
from app.services.skills import clean_list
from app.services.resume_text import UnreadableResume, detect_kind, extract_text

log = logging.getLogger("hireloop.resumes")

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
CONTENT_TYPES = {"pdf": "application/pdf",
                 "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


class InvalidUpload(Exception):
    pass


def create(db: Session, user: User, data: bytes, filename: str) -> Resume:
    if len(data) > MAX_UPLOAD_BYTES:
        raise InvalidUpload("File is larger than 5 MB.")
    kind = detect_kind(data, filename or "")
    if kind is None:
        raise InvalidUpload("Upload a PDF or DOCX file.")

    resume_id = uuid.uuid4()
    path = f"{user.id}/resumes/{resume_id}.{kind}"  # never the user's filename
    storage.save(path, data, CONTENT_TYPES[kind])
    resume = Resume(id=resume_id, user_id=user.id, original_file_path=path,
                    filename=(filename or "")[-200:], status="parsing")
    db.add(resume)
    db.commit()
    job_queue.enqueue(db, "parse_resume", {"resume_id": str(resume_id)}, user_id=user.id)
    return resume


def get_for_user(db: Session, resume_id: uuid.UUID, user_id: uuid.UUID) -> Resume | None:
    return db.scalar(select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id))


def to_out(r: Resume) -> ResumeOut:
    return ResumeOut(id=str(r.id), status=r.status, filename=r.filename, error=r.error,
                     parsed=ParsedResume.model_validate(r.parsed_json) if r.parsed_json else None)


def parse_task(payload: dict, db: Session) -> dict:
    """Worker handler. Failures the user can fix are stored on the resume, not retried."""
    resume = db.get(Resume, uuid.UUID(payload["resume_id"]))
    if resume is None:
        return {"skipped": "resume deleted"}
    try:
        data = storage.read(resume.original_file_path)
        kind = resume.original_file_path.rsplit(".", 1)[-1]
        parsed = llm.generate("parse_resume", ParsedResume, extract_text(data, kind))
        resume.parsed_json = parsed.model_dump()
        resume.status, resume.error = "ready", None
    except UnreadableResume as e:
        resume.status, resume.error = "failed", str(e)
    except llm.LLMError as e:
        if e.retryable and not job_queue.is_last_attempt(payload):
            raise  # rate limit / outage: the queue tries again in a minute or two
        log.warning("parse_resume %s failed: %s", resume.id, e)  # our own message: no resume text
        resume.status, resume.error = "failed", "We couldn't read this resume automatically. Please try again."
    db.commit()
    return {"status": resume.status}


# ---- apply to profile -------------------------------------------------------------------------

def _month(value: str | None) -> date | None:
    """'2025-05' or '2025' -> date(2025, 5, 1). Anything else -> None (user can fix it in the form)."""
    if not value:
        return None
    try:
        parts = value.strip()[:7].split("-")
        return date(int(parts[0]), int(parts[1]) if len(parts) > 1 else 1, 1)
    except (ValueError, IndexError):
        return None


def _clip(value: str | None, n: int) -> str | None:
    value = (value or "").strip()
    return value[:n] or None


def _safe_url(url: str | None) -> str | None:
    """Core rule 10: only http(s)/mailto. Bare domains get https://, bare emails mailto:."""
    url = (url or "").strip()
    if not url or url.lower().startswith(("http://", "https://", "mailto:")):
        return url[:500] or None
    if re.fullmatch(r"[^@\s/]+@[^@\s/]+\.[^@\s/]+", url):
        return f"mailto:{url}"[:500]
    if "." in url and " " not in url and "@" not in url:
        return f"https://{url}"[:500]
    return None


def _links(links) -> list[dict]:
    out = []
    for l in links:
        url = _safe_url(l.url)
        if url:
            out.append({"label": _clip(l.label, 60) or "Link", "url": url})
    return out


def _web_url(url: str | None) -> str | None:
    url = _safe_url(url)
    return url if url and url.startswith("http") else None


def _bullets(bullets: list[str]) -> list[dict]:
    return [{"text": t.strip()[:500]} for t in bullets if t and t.strip()][:15]


def to_profile_data(parsed: ParsedResume, current: ProfileOut) -> ProfileData:
    """Resume sections replace the profile's sections; basics fall back to what the profile already has."""
    links = _links(parsed.links)
    known = {l["url"] for l in links}
    links += [l.model_dump() for l in current.links if l.url not in known]

    return ProfileData(
        full_name=_clip(parsed.full_name, 200) or current.full_name,
        headline=_clip(parsed.headline, 200) or current.headline,
        phone=_clip(parsed.phone, 30) or current.phone,
        location=_clip(parsed.location, 120) or current.location,
        summary=_clip(parsed.summary, 2000) or current.summary,
        years_experience=current.years_experience,  # never guessed from the resume
        country=current.country,
        links=links[:10],
        education=[
            {"degree": _clip(e.degree, 200) or "Degree", "institution": _clip(e.institution, 200) or "Institution",
             "score": _clip(e.score, 40), "start_date": _month(e.start_date), "end_date": _month(e.end_date)}
            for e in parsed.education if (e.degree or e.institution).strip()
        ][:10],
        experiences=[
            {"role": _clip(x.role, 200) or "Role", "company": _clip(x.company, 200) or "Company",
             "location": _clip(x.location, 120), "start_date": _month(x.start_date),
             "end_date": _month(x.end_date), "bullets": _bullets(x.bullets)}
            for x in parsed.experiences if (x.role or x.company).strip()
        ][:20],
        projects=[
            {"name": _clip(p.name, 200) or "Project", "description": _clip(p.description, 1000),
             "bullets": _bullets(p.bullets), "links": _links(p.links)[:5]}
            for p in parsed.projects if p.name.strip() or p.bullets
        ][:20],
        # Skills are added to the ones already on the profile (never removed by an import).
        skills=clean_list(current.skills + parsed.skills),
        certifications=[
            {"name": _clip(c.name, 200) or "Certificate", "issuer": _clip(c.issuer, 200),
             "issued_on": _month(c.issued_on), "url": _web_url(c.url)}
            for c in parsed.certifications if c.name.strip()
        ][:20],
        achievements=[
            {"title": _clip(a.title, 300) or _clip(a.description, 300),
             "description": _clip(a.description, 1000) if a.title.strip() else None,
             "achieved_on": _month(a.achieved_on)}
            for a in parsed.achievements if (a.title or a.description or "").strip()
        ][:20],
        positions=[
            {"role": _clip(x.role, 200) or "Role", "organization": _clip(x.organization, 200) or "Organization",
             "start_date": _month(x.start_date), "end_date": _month(x.end_date),
             "description": _clip(x.description, 1000)}
            for x in parsed.positions if (x.role or x.organization).strip()
        ][:10],
        coursework=[c for c in (_clip(c, 100) for c in parsed.coursework) if c][:30],
    )


def apply_to_profile(db: Session, user: User, resume: Resume, edited: ParsedResume | None) -> ProfileOut:
    """`edited` is the reviewed version from the UI; without it the parsed data is used as-is."""
    parsed = edited or ParsedResume.model_validate(resume.parsed_json)
    if edited is not None:
        resume.parsed_json = edited.model_dump()  # keep what the user approved
    current = profile_svc.get_profile(db, user)
    return profile_svc.replace_profile(db, user, to_profile_data(parsed, current))
