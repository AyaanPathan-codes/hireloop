import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import CurrentUser, get_current_user
from app.schemas.skill import SkillAnswerOut, SkillConfirmIn
from app.services import skill_answers
from app.services.profile import ensure_user

router = APIRouter(prefix="/skills", tags=["skills"])


@router.post("/confirm", response_model=SkillAnswerOut)
def confirm_skill(data: SkillConfirmIn, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return skill_answers.answer(db, ensure_user(db, user.id, user.email).id, data)


@router.get("/answers", response_model=list[SkillAnswerOut])
def list_answers(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """Skills the user said yes (with where) or no to."""
    return skill_answers.list_answers(db, ensure_user(db, user.id, user.email).id)


@router.delete("/answers/{skill_id}", status_code=204)
def forget_answer(skill_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    if not skill_answers.forget(db, ensure_user(db, user.id, user.email).id, skill_id):
        raise AppError("NOT_FOUND", "No answer saved for this skill.", 404)
    return Response(status_code=204)
