from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import CurrentUser, get_current_user
from app.schemas.skill import SkillAnswerOut, SkillConfirmIn
from app.services import skill_answers
from app.services.profile import ensure_user

router = APIRouter(prefix="/skills", tags=["skills"])


@router.post("/confirm", response_model=SkillAnswerOut)
def confirm_skill(data: SkillConfirmIn, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return skill_answers.answer(db, ensure_user(db, user.id, user.email).id, data)
