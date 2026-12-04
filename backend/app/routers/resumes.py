import uuid

from fastapi import APIRouter, Body, Depends, UploadFile
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import CurrentUser, get_current_user
from app.schemas.profile import ProfileOut
from app.schemas.resume import ParsedResume, ResumeOut
from app.services import profile as profile_svc
from app.services import resumes as svc

router = APIRouter(prefix="/resumes", tags=["resumes"])


def _owned(db: Session, resume_id: uuid.UUID, user: CurrentUser):
    resume = svc.get_for_user(db, resume_id, uuid.UUID(user.id))
    if resume is None:
        raise AppError("NOT_FOUND", "Resume not found.", status=404)
    return resume


@router.post("", response_model=ResumeOut, status_code=202)
async def upload(file: UploadFile, user: CurrentUser = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    data = await file.read(svc.MAX_UPLOAD_BYTES + 1)
    u = profile_svc.ensure_user(db, user.id, user.email)
    try:
        resume = svc.create(db, u, data, file.filename or "")
    except svc.InvalidUpload as e:
        raise AppError("INVALID_UPLOAD", str(e), status=400)
    return svc.to_out(resume)


@router.get("/{resume_id}", response_model=ResumeOut)
def get(resume_id: uuid.UUID, user: CurrentUser = Depends(get_current_user),
        db: Session = Depends(get_db)):
    return svc.to_out(_owned(db, resume_id, user))


@router.post("/{resume_id}/apply-to-profile", response_model=ProfileOut)
def apply(resume_id: uuid.UUID, edited: ParsedResume | None = Body(default=None),
          user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = _owned(db, resume_id, user)
    if resume.status != "ready":
        raise AppError("RESUME_NOT_READY", "This resume hasn't finished parsing.", status=409)
    u = profile_svc.ensure_user(db, user.id, user.email)
    return svc.apply_to_profile(db, u, resume, edited)
