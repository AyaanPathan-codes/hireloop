"""Worker loop: `python -m app.workers.runner`. Polls background_jobs (CLAUDE.md section 12)."""
import logging
import time

from app.core.db import SessionLocal
from app.services.job_queue import run_one
from app.workers.tasks import HANDLERS

log = logging.getLogger("hireloop.worker")
IDLE_SLEEP_SECONDS = 2


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    log.info("worker started, handling: %s", ", ".join(HANDLERS))
    while True:
        try:
            with SessionLocal() as db:
                worked = run_one(db, HANDLERS)
        except Exception:  # noqa: BLE001  (database blips must not kill the worker)
            log.exception("worker loop error")
            worked = False
        if not worked:
            time.sleep(IDLE_SLEEP_SECONDS)


if __name__ == "__main__":
    main()
