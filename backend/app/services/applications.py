"""Job tracker (step 7): the jobs a user is applying to, as cards on a board.

Rules:
- One card per job per user (adding the same job again returns the existing card).
- Moving to "applied" sets applied_at (if not set) and a follow-up date 7 days later (if not set).
- "offer" and "rejected" clear the follow-up: there is nothing to chase.
- A card may point to one of the user's own tailored resumes (the one they applied with).
"""
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Application, Job, TailoredResume, User
from app.schemas.application import ApplicationIn, ApplicationOut, ApplicationPatch
from app.services.jobs import _visible

FOLLOW_UP_DAYS = 7
WAITING = ("applied", "interview")  # statuses where a follow-up makes sense


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(d: datetime | None) -> datetime | None:
    return d if d is None or d.tzinfo else d.replace(tzinfo=timezone.utc)


def _uuid(value: str | None, what: str) -> uuid.UUID | None:
    if not value:
        return None
    try:
        return uuid.UUID(value)
    except ValueError:
        raise AppError("NOT_FOUND", f"{what} not found.", 404)


def _safe_url(url: str | None) -> str | None:
    """Core rule 10: http(s) links only."""
    if not url:
        return None
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise AppError("VALIDATION_ERROR", "The job link must start with http:// or https://.", 422)
    return url.strip()


def _own_resume(db: Session, user: User, value: str | None) -> uuid.UUID | None:
    rid = _uuid(value, "Tailored resume")
    if rid is None:
        return None
    tr = db.get(TailoredResume, rid)
    if tr is None or tr.user_id != user.id or tr.deleted_at is not None:
        raise AppError("NOT_FOUND", "Tailored resume not found.", 404)
    return rid


def _get(db: Session, user: User, app_id: uuid.UUID) -> Application:
    a = db.scalar(select(Application).where(Application.id == app_id, Application.user_id == user.id))
    if a is None:
        raise AppError("NOT_FOUND", "Application not found.", 404)
    return a


def _set_status(a: Application, status: str) -> None:
    a.status = status
    if status == "applied":
        a.applied_at = a.applied_at or _now()
        a.follow_up_at = a.follow_up_at or _aware(a.applied_at) + timedelta(days=FOLLOW_UP_DAYS)
    elif status in ("offer", "rejected"):
        a.follow_up_at = None


def to_out(db: Session, a: Application, jobs: dict[uuid.UUID, Job] | None = None) -> ApplicationOut:
    job = (jobs or {}).get(a.job_id) if jobs is not None else (db.get(Job, a.job_id) if a.job_id else None)
    follow = _aware(a.follow_up_at)
    return ApplicationOut(
        id=str(a.id), job_id=str(a.job_id) if a.job_id else None, company=a.company, title=a.title,
        location=job.location if job else None, job_url=a.job_url or (job.source_url if job else None),
        status=a.status, applied_at=_aware(a.applied_at), follow_up_at=follow,
        follow_up_due=bool(follow and follow <= _now() and a.status in WAITING), notes=a.notes,
        tailored_resume_id=str(a.tailored_resume_id) if a.tailored_resume_id else None,
        created_at=_aware(a.created_at), updated_at=_aware(a.updated_at),
    )


def list_own(db: Session, user: User, job_id: str | None = None) -> list[ApplicationOut]:
    stmt = select(Application).where(Application.user_id == user.id)
    if job_id:
        stmt = stmt.where(Application.job_id == _uuid(job_id, "Job"))
    rows = list(db.scalars(stmt.order_by(Application.updated_at.desc(), Application.created_at.desc()).limit(500)))
    ids = {a.job_id for a in rows if a.job_id}
    jobs = {j.id: j for j in db.scalars(select(Job).where(Job.id.in_(ids)))} if ids else {}
    return [to_out(db, a, jobs) for a in rows]


def create(db: Session, user: User, data: ApplicationIn) -> tuple[Application, bool]:
    """Returns (card, created). The same job twice gives back the existing card."""
    job = None
    if data.job_id:
        job = db.scalar(_visible(user.id).where(Job.id == _uuid(data.job_id, "Job")))
        if job is None:
            raise AppError("NOT_FOUND", "Job not found.", 404)
        existing = db.scalar(select(Application).where(Application.user_id == user.id, Application.job_id == job.id))
        if existing is not None:
            return existing, False
    company = (data.company or (job.company if job else "") or "").strip()
    title = (data.title or (job.title if job else "") or "").strip()
    if not job and not (company and title):
        raise AppError("VALIDATION_ERROR", "Add the company and the job title.", 422)
    a = Application(user_id=user.id, job_id=job.id if job else None, company=company[:200] or "Company",
                    title=title[:300] or "Job", job_url=None if job else _safe_url(data.job_url),
                    notes=data.notes or None, tailored_resume_id=_own_resume(db, user, data.tailored_resume_id))
    _set_status(a, data.status)
    db.add(a)
    db.commit()
    return a, True


def update(db: Session, user: User, app_id: uuid.UUID, data: ApplicationPatch) -> Application:
    a = _get(db, user, app_id)
    sent = data.model_fields_set
    for field in ("company", "title"):
        if field in sent and getattr(data, field):
            setattr(a, field, getattr(data, field))
    if "notes" in sent:
        a.notes = data.notes or None
    if "job_url" in sent:
        a.job_url = _safe_url(data.job_url)
    if "tailored_resume_id" in sent:
        a.tailored_resume_id = _own_resume(db, user, data.tailored_resume_id)
    if "applied_at" in sent:
        a.applied_at = _aware(data.applied_at)
    if "follow_up_at" in sent:
        a.follow_up_at = _aware(data.follow_up_at)
    if "status" in sent and data.status and data.status != a.status:
        _set_status(a, data.status)
    db.commit()
    return a


def mark_applied(db: Session, user: User, app_id: uuid.UUID, tailored_resume_id: str | None) -> Application:
    """CLAUDE.md section 7: applied now, follow up in 7 days."""
    a = _get(db, user, app_id)
    if tailored_resume_id:
        a.tailored_resume_id = _own_resume(db, user, tailored_resume_id)
    a.status, a.applied_at = "applied", _now()
    a.follow_up_at = a.applied_at + timedelta(days=FOLLOW_UP_DAYS)
    db.commit()
    return a


def delete(db: Session, user: User, app_id: uuid.UUID) -> None:
    db.delete(_get(db, user, app_id))
    db.commit()
