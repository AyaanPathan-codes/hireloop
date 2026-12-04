import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import CurrentUser, get_current_user
from app.schemas.profile import LinkCheckJob, MissingInfo, ProfileData, ProfileOut
from app.services import job_queue
from app.services import profile as svc

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("", response_model=ProfileOut)
def get_profile(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.get_profile(db, svc.ensure_user(db, user.id, user.email))


@router.put("", response_model=ProfileOut)
def put_profile(
    data: ProfileData,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return svc.replace_profile(db, svc.ensure_user(db, user.id, user.email), data)


@router.get("/missing-info", response_model=list[MissingInfo])
def missing_info(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    u = svc.ensure_user(db, user.id, user.email)
    return svc.missing_info(svc.get_profile(db, u))


@router.post("/check-links", response_model=LinkCheckJob, status_code=202)
def check_links(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    u = svc.ensure_user(db, user.id, user.email)
    urls = svc.all_link_urls(svc.get_profile(db, u))
    job = job_queue.enqueue(db, "check_links", {"urls": urls}, user_id=u.id)
    return LinkCheckJob(job_id=str(job.id), status=job.status)


@router.get("/check-links/{job_id}", response_model=LinkCheckJob)
def check_links_status(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = job_queue.get_for_user(db, job_id, uuid.UUID(user.id))
    if job is None:
        raise AppError("NOT_FOUND", "Link check not found.", status=404)
    links = (job.result or {}).get("links", []) if job.status == "done" else []
    return LinkCheckJob(job_id=str(job.id), status=job.status, links=links)
