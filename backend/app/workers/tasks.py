"""Job type -> handler. Each handler takes the job payload and returns a JSON-able result."""
from app.services.link_check import check_links


def check_links_task(payload: dict) -> dict:
    return {"links": check_links(payload.get("urls", []))}


HANDLERS = {
    "check_links": check_links_task,
}
