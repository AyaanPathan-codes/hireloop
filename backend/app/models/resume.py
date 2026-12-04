import uuid

from sqlalchemy import ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.background_job import JsonB
from app.models.base import Timestamped, uuid_pk


class Resume(Timestamped, Base):
    __tablename__ = "resumes"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    original_file_path: Mapped[str] = mapped_column(String(300))
    filename: Mapped[str | None] = mapped_column(String(200))
    parsed_json: Mapped[dict | None] = mapped_column(JsonB)
    status: Mapped[str] = mapped_column(String(20), default="parsing")  # parsing | ready | failed
    error: Mapped[str | None] = mapped_column(Text)  # user-facing reason when failed
