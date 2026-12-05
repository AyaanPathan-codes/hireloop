import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import CurrentUser, get_current_user
from app.models import Job
from app.schemas.application import ReferralIn, ReferralOut
from app.schemas.job import JobBasicsIn, JobDetail, JobPage, JobUrlIn, ManualJobIn
from app.services import job_url, referral
from app.services import jobs as svc
from app.services.profile import ensure_user

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=JobPage)
def list_jobs(q: str | None = None, location: str | None = None, level: str | None = None,
              source: str | None = Query(default=None, pattern="^(mine|feed)$"), internship: bool = False,
              city: str | None = Query(default=None, max_length=30),
              posted_within: int | None = Query(default=None, ge=1, le=90),
              page: int = Query(default=1, ge=1, le=500),
              user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.search(db, ensure_user(db, user.id, user.email), q, location, level, page, source, internship,
                      city, posted_within)


@router.post("/manual", response_model=JobDetail, status_code=201)
def paste_job(data: ManualJobIn, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    u = ensure_user(db, user.id, user.email)
    job = svc.create_manual(db, u, data)
    return svc.get_detail(db, u, job.id)


@router.post("/from-url", response_model=JobDetail, status_code=201)
def job_from_url(data: JobUrlIn, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """Read the post behind a link (public job-board APIs or the page itself), then same as a paste."""
    u = ensure_user(db, user.id, user.email)
    existing = svc.find_by_url(db, u, job_url.canonical_url(data.url))
    if existing:
        return svc.get_detail(db, u, existing.id)
    try:
        fetched = job_url.fetch(data.url)
    except job_url.JobUrlError as e:
        raise AppError(e.code, str(e), status=422)
    job = svc.create_manual(db, u, ManualJobIn(description=fetched.description, title=fetched.title,
                                               company=fetched.company, location=fetched.location,
                                               source_url=data.url.strip()))
    return svc.get_detail(db, u, job.id)


@router.patch("/{job_id}", response_model=JobDetail)
def edit_job(job_id: uuid.UUID, data: JobBasicsIn, user: CurrentUser = Depends(get_current_user),
             db: Session = Depends(get_db)):
    u = ensure_user(db, user.id, user.email)
    if svc.update_basics(db, u, job_id, data) is None:
        raise AppError("NOT_FOUND", "Job not found.", status=404)
    return svc.get_detail(db, u, job_id)


@router.post("/{job_id}/referral-message", response_model=ReferralOut)
def referral_message(job_id: uuid.UUID, data: ReferralIn, user: CurrentUser = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    """A draft asking someone at the company for a referral. Free, not saved."""
    u = ensure_user(db, user.id, user.email)
    job = db.scalar(svc._visible(u.id).where(Job.id == job_id))
    if job is None:
        raise AppError("NOT_FOUND", "Job not found.", status=404)
    return referral.draft(db, u, job, data)


@router.get("/{job_id}", response_model=JobDetail)
def get_job(job_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    detail = svc.get_detail(db, ensure_user(db, user.id, user.email), job_id)
    if detail is None:
        raise AppError("NOT_FOUND", "Job not found.", status=404)
    return detail
