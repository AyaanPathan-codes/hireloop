"""Answers to "Have you used X?" (core rule 1), stored in user_skills so the question isn't asked again.

confirmed: the user said yes and where (evidence). declined: the user said no.
A skill already on the resume/profile stays a `resume` row whatever the answer.
"""
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import UserSkill
from app.schemas.skill import SkillAnswerOut, SkillConfirmIn
from app.services import matching
from app.services.profile import get_or_create_skills


def answer(db: Session, user_id: uuid.UUID, data: SkillConfirmIn) -> SkillAnswerOut:
    skill = get_or_create_skills(db, [data.skill])[0]
    us = db.get(UserSkill, (user_id, skill.id))
    if us is None:
        us = UserSkill(user_id=user_id, skill_id=skill.id, source=data.decision, evidence=data.evidence)
        db.add(us)
    elif us.source != "resume":
        us.source, us.evidence = data.decision, data.evidence
    db.commit()
    return SkillAnswerOut(skill_id=str(skill.id), skill=skill.name, source=us.source, evidence=us.evidence)


def list_answers(db: Session, user_id: uuid.UUID) -> list[SkillAnswerOut]:
    rows = db.scalars(select(UserSkill).where(UserSkill.user_id == user_id,
                                              UserSkill.source.in_(("confirmed", "declined"))))
    out = [SkillAnswerOut(skill_id=str(us.skill_id), skill=us.skill.name, source=us.source, evidence=us.evidence)
           for us in rows]
    return sorted(out, key=lambda a: (a.source != "confirmed", a.skill.lower()))


def forget(db: Session, user_id: uuid.UUID, skill_id: uuid.UUID) -> bool:
    """Undo an answer: the question can be asked again. Skills on the resume/profile are not touched."""
    us = db.get(UserSkill, (user_id, skill_id))
    if us is None or us.source not in ("confirmed", "declined"):
        return False
    db.delete(us)
    db.commit()
    return True


def load(db: Session, user_id: uuid.UUID) -> tuple[dict[str, str], set[str]]:
    """({matching key: evidence} for confirmed skills, {matching keys} of declined skills)."""
    confirmed: dict[str, str] = {}
    declined: set[str] = set()
    rows = db.scalars(select(UserSkill).where(UserSkill.user_id == user_id,
                                              UserSkill.source.in_(("confirmed", "declined"))))
    for us in rows:
        k = matching.key(us.skill.name)
        if us.source == "confirmed":
            confirmed[k] = us.evidence or ""
        else:
            declined.add(k)
    return confirmed, declined
