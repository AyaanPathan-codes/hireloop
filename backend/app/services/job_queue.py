"""Postgres-backed job queue. Services enqueue; app.workers.runner claims and runs."""
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import BackgroundJob

MAX_ATTEMPTS = 3
ATTEMPT_KEY = "_attempt"  # added to the payload handlers receive (not stored)


def is_last_attempt(payload: dict) -> bool:
    """Handlers re-raise temporary errors (so the queue retries) unless this is the last try."""
    return payload.get(ATTEMPT_KEY, MAX_ATTEMPTS) >= MAX_ATTEMPTS


def _now() -> datetime:
    return datetime.now(timezone.utc)


def enqueue(db: Session, type_: str, payload: dict, user_id: uuid.UUID | None = None) -> BackgroundJob:
    job = BackgroundJob(type=type_, payload=payload, user_id=user_id, status="queued", run_after=_now())
    db.add(job)
    db.commit()
    return job


def get_for_user(db: Session, job_id: uuid.UUID, user_id: uuid.UUID) -> BackgroundJob | None:
    return db.scalar(select(BackgroundJob).where(BackgroundJob.id == job_id, BackgroundJob.user_id == user_id))


def claim_next(db: Session) -> BackgroundJob | None:
    """Take one due job. SKIP LOCKED lets several workers run without taking the same job."""
    job = db.scalar(
        select(BackgroundJob)
        .where(BackgroundJob.status == "queued",
               or_(BackgroundJob.run_after.is_(None), BackgroundJob.run_after <= _now()))
        .order_by(BackgroundJob.run_after)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if job is None:
        db.rollback()
        return None
    job.status = "running"
    job.attempts += 1
    db.commit()
    return job


def run_one(db: Session, handlers: dict[str, Callable[[dict, Session], dict]]) -> bool:
    """Claim and run one job. Returns False when the queue is empty."""
    job = claim_next(db)
    if job is None:
        return False
    handler = handlers.get(job.type)
    try:
        if handler is None:
            raise ValueError(f"no handler for job type {job.type!r}")
        job.result = handler({**job.payload, ATTEMPT_KEY: job.attempts}, db)
        job.status, job.last_error = "done", None
    except Exception as e:  # noqa: BLE001  (any task failure is recorded, never crashes the worker)
        job.last_error = f"{type(e).__name__}: {e}"[:500]
        if job.attempts < MAX_ATTEMPTS:
            job.status = "queued"
            job.run_after = _now() + timedelta(seconds=30 * 2 ** job.attempts)
        else:
            job.status = "failed"
    db.commit()
    return True
