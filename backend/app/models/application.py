import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import Timestamped, uuid_pk

STATUSES = ("saved", "applied", "interview", "offer", "rejected")


class Application(Timestamped, Base):
    """One job the user is tracking (CLAUDE.md section 5, step 7). A job from the feed or pasted (job_id), or one
    typed in by hand (job_id null: company, title and an optional link)."""
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_applications_user_job"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("jobs.id", ondelete="SET NULL"),
                                                     index=True, nullable=True)
    tailored_resume_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("tailored_resumes.id", ondelete="SET NULL"), nullable=True)
    company: Mapped[str] = mapped_column(String(200), default="")
    title: Mapped[str] = mapped_column(String(300), default="")
    job_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)  # typed-in jobs; http(s) only
    status: Mapped[str] = mapped_column(String(20), default="saved")  # one of STATUSES
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    follow_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                 onupdate=func.now())
