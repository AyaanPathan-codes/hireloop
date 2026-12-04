import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String, Text, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import Timestamped, uuid_pk

JsonB = JSON().with_variant(JSONB(), "postgresql")


class BackgroundJob(Timestamped, Base):
    """Work queue polled by app.workers.runner (CLAUDE.md section 5)."""

    __tablename__ = "background_jobs"

    id: Mapped[uuid.UUID] = uuid_pk()
    type: Mapped[str] = mapped_column(String(40))
    # Owner, so a user can only read their own job's status/result.
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    payload: Mapped[dict] = mapped_column(JsonB, default=dict)
    result: Mapped[dict | None] = mapped_column(JsonB)
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_error: Mapped[str | None] = mapped_column(Text)
