import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import CurrentUser, get_current_user
from app.schemas.application import ApplicationIn, ApplicationOut, ApplicationPatch, MarkAppliedIn
from app.services import applications as svc
from app.services.profile import ensure_user

router = APIRouter(prefix="/applications", tags=["applications"])


@router.get("", response_model=list[ApplicationOut])
def list_mine(job_id: str | None = Query(default=None, max_length=40),
              user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.list_own(db, ensure_user(db, user.id, user.email), job_id)


@router.post("", response_model=ApplicationOut, status_code=201)
def add(data: ApplicationIn, response: Response, user: CurrentUser = Depends(get_current_user),
        db: Session = Depends(get_db)):
    a, created = svc.create(db, ensure_user(db, user.id, user.email), data)
    if not created:
        response.status_code = 200  # already on the board
    return svc.to_out(db, a)


@router.patch("/{app_id}", response_model=ApplicationOut)
def change(app_id: uuid.UUID, data: ApplicationPatch, user: CurrentUser = Depends(get_current_user),
           db: Session = Depends(get_db)):
    return svc.to_out(db, svc.update(db, ensure_user(db, user.id, user.email), app_id, data))


@router.post("/{app_id}/mark-applied", response_model=ApplicationOut)
def mark_applied(app_id: uuid.UUID, data: MarkAppliedIn | None = None,
                 user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    u = ensure_user(db, user.id, user.email)
    return svc.to_out(db, svc.mark_applied(db, u, app_id, data.tailored_resume_id if data else None))


@router.delete("/{app_id}", status_code=204)
def remove(app_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    svc.delete(db, ensure_user(db, user.id, user.email), app_id)
