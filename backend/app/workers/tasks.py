"""Job type -> handler(payload, db). Each returns a JSON-able result stored on the job."""
from sqlalchemy.orm import Session

from app.services import jobs, resumes
from app.services.link_check import check_links


def check_links_task(payload: dict, _db: Session) -> dict:
    return {"links": check_links(payload.get("urls", []))}


HANDLERS = {
    "check_links": check_links_task,
    "parse_resume": resumes.parse_task,
    "extract_job": jobs.extract_task,
    "match_job": jobs.match_task,
}
