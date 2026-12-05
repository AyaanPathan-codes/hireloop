import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.background_job import JsonB
from app.models.base import Timestamped, uuid_pk
from app.models.skill import Skill


class Job(Timestamped, Base):
    """Shared across users. Manual (pasted) jobs are visible only to the user who pasted them.

    Full-text search uses a Postgres-only generated column `search_vector` (created in the migration,
    not mapped here, so tests can run on SQLite).
    """

    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("source", "source_id"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    source: Mapped[str] = mapped_column(String(20))  # adzuna | greenhouse | lever | ashby | manual
    source_id: Mapped[str] = mapped_column(String(200))
    source_url: Mapped[str | None] = mapped_column(String(1000))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)  # manual jobs only
    company: Mapped[str | None] = mapped_column(String(200))
    title: Mapped[str | None] = mapped_column(String(300))
    location: Mapped[str | None] = mapped_column(String(200))
    country: Mapped[str] = mapped_column(String(2), default="IN", server_default="IN")
    description: Mapped[str] = mapped_column(Text)
    experience_min_years: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    experience_max_years: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    experience_label: Mapped[str] = mapped_column(String(20), default="unknown")
    fit_warning: Mapped[str | None] = mapped_column(Text)
    description_hash: Mapped[str] = mapped_column(String(64), index=True)
    # Skill extraction (LLM, once per job): new (fetched; starts when someone opens it) | pending | ready | failed
    analysis_status: Mapped[str] = mapped_column(String(20), default="pending")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # as the source reports it
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # no longer listed by its source
    skills: Mapped[list["JobSkill"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class JobSkill(Base):
    __tablename__ = "job_skills"

    job_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)
    importance: Mapped[str] = mapped_column(String(20), default="required")  # required | nice_to_have
    # Same number = alternatives ("Java or Go"): having any one of them meets the requirement.
    alt_group: Mapped[int | None] = mapped_column(Integer)
    skill: Mapped[Skill] = relationship(lazy="joined")


class JobAnalysis(Timestamped, Base):
    """AI skill matching for one user and job (only the skills the rules couldn't place).

    Valid while `profile_hash` equals the hash of the user's current profile (services/matching.py).
    `ai_matches`: {matching_key: {"status": "have"|"ask"|"gap", "evidence": str|None}}.
    """

    __tablename__ = "job_analyses"
    __table_args__ = (UniqueConstraint("user_id", "job_id"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("jobs.id", ondelete="CASCADE"))
    profile_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending | ready | failed
    ai_matches: Mapped[dict] = mapped_column(JsonB, default=dict)
