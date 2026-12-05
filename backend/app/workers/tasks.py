"""Job type -> handler(payload, db). Each returns a JSON-able result stored on the job."""
from sqlalchemy.orm import Session

from app.services import job_fetcher, jobs, resumes, tailoring
from app.services.link_check import check_links


def check_links_task(payload: dict, _db: Session) -> dict:
    return {"links": check_links(payload.get("urls", []))}


HANDLERS = {
    "check_links": check_links_task,
    "parse_resume": resumes.parse_task,
    "extract_job": jobs.extract_task,
    "match_job": jobs.match_task,
    "fetch_jobs": job_fetcher.fetch_all_task,
    "fetch_board": job_fetcher.fetch_board_task,
    "fetch_adzuna": job_fetcher.fetch_adzuna_task,
    "build_resume": tailoring.build_task,
}
