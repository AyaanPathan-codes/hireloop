from typing import Literal

from pydantic import BaseModel, Field, model_validator


class SkillConfirmIn(BaseModel):
    """Answer to "Have you used X?" (core rule 1). A yes needs where they used it."""

    skill: str = Field(min_length=1, max_length=60)
    decision: Literal["confirmed", "declined"]
    evidence: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def _evidence_for_yes(self):
        self.skill = self.skill.strip()
        self.evidence = (self.evidence or "").strip() or None
        if not self.skill:
            raise ValueError("Skill name is empty.")
        if self.decision == "confirmed" and not self.evidence:
            raise ValueError("Say where you used this skill.")
        if self.decision == "declined":
            self.evidence = None
        return self


class SkillAnswerOut(BaseModel):
    skill_id: str | None = None
    skill: str
    source: str  # resume | confirmed | declined
    evidence: str | None = None
