import uuid

from sqlalchemy import ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.background_job import JsonB
from app.models.base import Timestamped, uuid_pk


class TailoredResume(Timestamped, Base):
    """One tailored resume per request (build step 6). Counts against the free monthly quota when created;
    rebuilds of the same row within 24 hours are free (CLAUDE.md section 7)."""

    __tablename__ = "tailored_resumes"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # null: a general ATS-friendly resume, not for one job
    job_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("jobs.id", ondelete="CASCADE"), index=True,
                                                     nullable=True)
    template: Mapped[str] = mapped_column(String(30), default="classic")
    pages: Mapped[int] = mapped_column(Integer, default=1)  # asked for: 1 or 2
    # {"pinned": [bullet ids put back by the user], "cut": [...], "rewrites": {...}, "pages": n, "warning": ..}
    layout_json: Mapped[dict | None] = mapped_column(JsonB)
    pdf_path: Mapped[str | None] = mapped_column(String(300))
    tex_path: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(20), default="building")  # building | ready | failed
    error: Mapped[str | None] = mapped_column(Text)  # user-facing reason when failed
