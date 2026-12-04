import uuid

from sqlalchemy import ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import Timestamped, uuid_pk


class Skill(Timestamped, Base):
    """Global master list. `embedding vector(1536)` is added in build step 5 (matching)."""

    __tablename__ = "skills"

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(60))
    normalized_name: Mapped[str] = mapped_column(String(60), unique=True)
    category: Mapped[str | None] = mapped_column(String(40))


class UserSkill(Timestamped, Base):
    """source: resume (on the user's resume/profile) | confirmed (said yes for a job) | declined."""

    __tablename__ = "user_skills"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)
    source: Mapped[str] = mapped_column(String(20), default="resume")
    evidence: Mapped[str | None] = mapped_column(Text)
    skill: Mapped[Skill] = relationship(lazy="joined")
