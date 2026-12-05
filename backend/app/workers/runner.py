"""Background job worker. Polls background_jobs (CLAUDE.md section 12).

Two ways to run it:
- inside the API process (default, RUN_WORKER_IN_API=true): one Render service, cheapest
- standalone: `python -m app.workers.runner` (set RUN_WORKER_IN_API=false on the API when you scale)
Several workers can run at once: jobs are claimed with SKIP LOCKED.
"""
import logging
import threading
import time

from app.core.db import SessionLocal
from app.services.job_fetcher import schedule_if_due
from app.services.job_queue import run_one
from app.services.tailoring import cleanup_files
from app.workers.tasks import HANDLERS

log = logging.getLogger("hireloop.worker")
IDLE_SLEEP_SECONDS = 2
SCHEDULE_CHECK_SECONDS = 300  # how often to check whether a job fetch is due


def run_forever(stop: threading.Event) -> None:
    log.info("worker started, handling: %s", ", ".join(HANDLERS))
    next_schedule_check = 0.0
    while not stop.is_set():
        if time.monotonic() >= next_schedule_check:
            next_schedule_check = time.monotonic() + SCHEDULE_CHECK_SECONDS
            try:
                with SessionLocal() as db:
                    if schedule_if_due(db):
                        log.info("job feed fetch queued")
                    if (n := cleanup_files(db)):
                        log.info("deleted %d generated resume files", n)
            except Exception:  # noqa: BLE001  (scheduling problems must not kill the worker)
                log.exception("job feed scheduling error")
        try:
            with SessionLocal() as db:
                worked = run_one(db, HANDLERS)
        except Exception:  # noqa: BLE001  (database blips must not kill the worker)
            log.exception("worker loop error")
            worked = False
        if not worked:
            stop.wait(IDLE_SLEEP_SECONDS)
    log.info("worker stopped")


def start_in_background() -> tuple[threading.Thread, threading.Event]:
    """Used by the API at startup. Daemon thread, so it never blocks shutdown."""
    stop = threading.Event()
    thread = threading.Thread(target=run_forever, args=(stop,), name="hireloop-worker", daemon=True)
    thread.start()
    return thread, stop


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        run_forever(threading.Event())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
