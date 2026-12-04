from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import CurrentUser, get_current_user
from app.schemas.profile import MissingInfo, ProfileData, ProfileOut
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
