import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import CurrentUser, get_current_user
from app.schemas.job import JobDetail, JobPage, ManualJobIn
from app.services import jobs as svc
from app.services.profile import ensure_user

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=JobPage)
def list_jobs(q: str | None = None, location: str | None = None, level: str | None = None,
              page: int = Query(default=1, ge=1, le=500),
              user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.search(db, ensure_user(db, user.id, user.email), q, location, level, page)


@router.post("/manual", response_model=JobDetail, status_code=201)
def paste_job(data: ManualJobIn, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    u = ensure_user(db, user.id, user.email)
    job = svc.create_manual(db, u, data)
    return svc.get_detail(db, u, job.id)


@router.get("/{job_id}", response_model=JobDetail)
def get_job(job_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    detail = svc.get_detail(db, ensure_user(db, user.id, user.email), job_id)
    if detail is None:
        raise AppError("NOT_FOUND", "Job not found.", status=404)
    return detail
