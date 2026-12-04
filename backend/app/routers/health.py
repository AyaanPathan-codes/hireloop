from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.db import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    """Public check used by Render. Also confirms the database answers."""
    db.execute(text("select 1"))
    return {"status": "ok"}
