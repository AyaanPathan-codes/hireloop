"""Job feed (build step 4b): company boards (Greenhouse, Lever, Ashby) and Adzuna India.

Fetched jobs are shared by all users. Experience labels come from the rules at once (free);
skills are read by the LLM only when someone opens the job (analysis_status "new"), to keep
LLM costs and rate limits low. Jobs no longer listed by their board get `closed_at`.
"""
import html
import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models import BackgroundJob, Job, JobAnalysis, JobSkill
from app.services import experience, job_queue
from app.services.job_sources import BOARDS
from app.services.job_url import MAX_TEXT, _clean, html_to_text
from app.services.jobs import description_hash

log = logging.getLogger("hireloop.job_fetcher")
TIMEOUT = httpx.Timeout(30.0, connect=10.0)
HEADERS = {"User-Agent": "GetTailrdJobFeed/1.0"}
INDIA = re.compile(
    r"\b(india|bengaluru|bangalore|mumbai|pune|hyderabad|chennai|delhi|gurgaon|gurugram|noida|kolkata|"
    r"ahmedabad|jaipur|kochi|chandigarh|indore|coimbatore|thiruvananthapuram|trivandrum|mysuru|mysore|"
    r"nagpur|bhubaneswar|vadodara|surat|lucknow|goa)\b", re.I)
ADZUNA_CLOSE_AFTER = timedelta(days=21)
# Newest IT jobs are mostly senior: a second search pulls entry-level ones for our users.
ADZUNA_SEARCHES = [{}, {"what_or": "fresher freshers intern internship trainee graduate"}]  # Adzuna search results are not a full list: close by age


@dataclass
class Posting:
    source: str
    source_id: str
    url: str | None
    title: str | None
    company: str | None
    location: str | None
    description: str | None  # None: a job we already have; its details were not fetched again
    posted_at: datetime | None


def in_india(location: str | None) -> bool:
    return bool(location and INDIA.search(location))


def _ts(value) -> datetime | None:
    try:
        if isinstance(value, (int, float)):  # Lever: milliseconds
            return datetime.fromtimestamp(value / 1000, tz=timezone.utc)
        if isinstance(value, str) and value:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, OSError):
        pass
    return None


def _greenhouse(client: httpx.Client, token: str, company: str) -> list[Posting]:
    res = client.get(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs", params={"content": "true"})
    res.raise_for_status()
    out = []
    for j in res.json().get("jobs", []):
        loc = (j.get("location") or {}).get("name")
        if in_india(loc):
            out.append(Posting("greenhouse", f"{token}:{j['id']}", j.get("absolute_url"), j.get("title"), company,
                               loc, html_to_text(html.unescape(j.get("content") or "")),
                               _ts(j.get("first_published") or j.get("updated_at"))))
    return out


def _lever(client: httpx.Client, token: str, company: str) -> list[Posting]:
    res = client.get(f"https://api.lever.co/v0/postings/{token}", params={"mode": "json"})
    res.raise_for_status()
    out = []
    for j in res.json():
        cats = j.get("categories") or {}
        loc = cats.get("location") or ", ".join(cats.get("allLocations") or [])
        if not in_india(loc):
            continue
        parts = [j.get("descriptionPlain") or ""]
        parts += [f"\n{x.get('text', '')}\n{html_to_text(x.get('content') or '')}" for x in j.get("lists") or []]
        parts.append(j.get("additionalPlain") or "")
        out.append(Posting("lever", f"{token}:{j['id']}", j.get("hostedUrl"), j.get("text"), company, loc,
                           _clean("\n".join(parts)), _ts(j.get("createdAt"))))
    return out


def _ashby(client: httpx.Client, token: str, company: str) -> list[Posting]:
    res = client.get(f"https://api.ashbyhq.com/posting-api/job-board/{token}")
    res.raise_for_status()
    out = []
    for j in res.json().get("jobs", []):
        if j.get("isListed") is False:
            continue
        locs = [j.get("location") or ""] + [s.get("location") or "" for s in j.get("secondaryLocations") or []]
        loc = next((l for l in locs if in_india(l)), None)
        if loc:
            text = j.get("descriptionPlain") or html_to_text(j.get("descriptionHtml") or "")
            out.append(Posting("ashby", f"{token}:{j['id']}", j.get("jobUrl"), j.get("title"), company, loc,
                               _clean(text), _ts(j.get("publishedAt"))))
    return out


SR_MAX_NEW = 300  # detail calls per company per run (first run of a big board fills up over a few runs)


def _smartrecruiters(client: httpx.Client, token: str, company: str, known: set[str], pause: float) -> list[Posting]:
    base = f"https://api.smartrecruiters.com/v1/companies/{token}/postings"
    out, offset, new = [], 0, 0
    while True:
        res = client.get(base, params={"country": "in", "limit": 100, "offset": offset})
        res.raise_for_status()
        items = res.json().get("content", [])
        for j in items:
            loc = j.get("location") or {}
            city = ", ".join(x for x in (loc.get("city"), loc.get("region"), "India") if x)
            sid = f"{token}:{j['id']}"
            if sid in known or new >= SR_MAX_NEW:
                if sid in known:
                    out.append(Posting("smartrecruiters", sid, None, j.get("name"), company, city, None,
                                       _ts(j.get("releasedDate"))))
                continue
            time.sleep(pause)
            d = client.get(f"{base}/{j['id']}")
            if d.status_code != 200:
                continue
            d = d.json()
            sections = (d.get("jobAd") or {}).get("sections") or {}
            text = "\n\n".join(html_to_text((sections.get(k) or {}).get("text") or "")
                                for k in ("jobDescription", "qualifications", "additionalInformation", "companyDescription"))
            out.append(Posting("smartrecruiters", sid, d.get("postingUrl") or d.get("applyUrl"), j.get("name"), company,
                               city, _clean(text), _ts(j.get("releasedDate"))))
            new += 1
        offset += len(items)
        if len(items) < 100 or offset >= res.json().get("totalFound", 0):
            return out


WD_MAX_NEW = 40  # detail calls (not just saved jobs) per company per run: Workday rate-limits hard
WD_PAUSE = 2.0


def _workday_india_query(client: httpx.Client, base: str, headers: dict) -> dict:
    """Use the site's own country filter when it has one ("India" in a location facet); text search otherwise."""
    res = client.post(f"{base}/jobs", headers=headers, json={"appliedFacets": {}, "limit": 1, "offset": 0, "searchText": ""})
    res.raise_for_status()

    def find(facets):
        for f in facets or []:
            for v in f.get("values") or []:
                if (v.get("descriptor") or "").strip().lower() == "india" and v.get("id"):
                    return f.get("facetParameter"), v["id"]
                if v.get("values"):  # nested facet groups
                    hit = find([{"facetParameter": v.get("facetParameter") or f.get("facetParameter"), "values": v["values"]}])
                    if hit:
                        return hit
        return None

    hit = find(res.json().get("facets"))
    if hit and hit[0]:
        return {"appliedFacets": {hit[0]: [hit[1]]}, "searchText": ""}
    return {"appliedFacets": {}, "searchText": "India"}


def _workday(client: httpx.Client, token: str, company: str, known: set[str], pause: float) -> list[Posting]:
    from app.services.job_sources import WORKDAY_SITES

    host, site = WORKDAY_SITES[token]
    base = f"https://{host}/wday/cxs/{token}/{site}"
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    query = _workday_india_query(client, base, headers)
    out, offset, new = [], 0, 0
    while new < WD_MAX_NEW:
        res = client.post(f"{base}/jobs", headers=headers, json={**query, "limit": 20, "offset": offset})
        res.raise_for_status()
        items = res.json().get("jobPostings") or []
        for j in items:
            path = j.get("externalPath") or ""
            sid = f"{token}:{path.rsplit('/', 1)[-1]}"
            listed_loc = j.get("locationsText") or ""
            if sid in known:
                out.append(Posting("workday", sid, None, j.get("title"), company,
                                   listed_loc if in_india(listed_loc) else None, None, None))
                continue
            if new >= WD_MAX_NEW:
                break
            new += 1  # every detail call counts, India or not
            time.sleep(pause)
            d = client.get(f"{base}{path}", headers=headers)
            if d.status_code != 200:
                continue
            info = d.json().get("jobPostingInfo") or {}
            locs = [info.get("location") or ""] + list(info.get("additionalLocations") or [])
            loc = next((l for l in locs if in_india(l)), None)
            if loc is None and not in_india(listed_loc):
                continue
            out.append(Posting("workday", sid, info.get("externalUrl") or f"https://{host}/en-US/{site}{path}",
                               info.get("title") or j.get("title"), company, loc or listed_loc,
                               html_to_text(info.get("jobDescription") or ""), _ts(info.get("startDate"))))
        offset += len(items)
        if len(items) < 20:
            break
    return out


PLATFORMS = {"greenhouse": _greenhouse, "lever": _lever, "ashby": _ashby}
DETAIL_PLATFORMS = {"smartrecruiters": (_smartrecruiters, 0.2), "workday": (_workday, WD_PAUSE)}
PARTIAL_LISTINGS = {"workday"}  # capped per run: close by age, not by "missing from this run"


def fetch_board(platform: str, token: str, company: str, transport: httpx.BaseTransport | None = None,
                known: set[str] | None = None, pause: float | None = None) -> list[Posting]:
    """`known`: source_ids we already have; detail-per-job platforms skip fetching those again."""
    with httpx.Client(timeout=TIMEOUT, headers=HEADERS, transport=transport) as client:
        if platform in DETAIL_PLATFORMS:
            fn, default_pause = DETAIL_PLATFORMS[platform]
            return fn(client, token, company, known or set(), default_pause if pause is None else pause)
        return PLATFORMS[platform](client, token, company)


@dataclass
class AdzunaRun:
    postings: list[Posting]
    calls: int  # requests made: they count against the plan's allowance
    stopped: str | None = None  # why we stopped early: "budget", "rate_limited", "auth"


def _adzuna_time(value) -> datetime | None:
    """Adzuna India writes local time (IST) with a "Z" suffix: "12:46Z" means 12:46 IST."""
    t = _ts(value)
    return t.replace(tzinfo=timezone(timedelta(hours=5, minutes=30))) if t is not None else None


def fetch_adzuna(settings: Settings, transport: httpx.BaseTransport | None = None,
                 max_calls: int | None = None) -> AdzunaRun:
    """IT jobs in India from the last week. Adzuna gives a snippet of the description, not all of it.
    Never makes more than `max_calls` requests; stops (no retry) when Adzuna says the limit is reached."""
    run = AdzunaRun([], 0)
    out = run.postings
    with httpx.Client(timeout=TIMEOUT, headers=HEADERS, transport=transport) as client:
        for extra in ADZUNA_SEARCHES:
            for page in range(1, settings.adzuna_pages + 1):
                if max_calls is not None and run.calls >= max_calls:
                    run.stopped = "budget"
                    return run
                run.calls += 1
                res = client.get(f"https://api.adzuna.com/v1/api/jobs/in/search/{page}", params={
                    "app_id": settings.adzuna_app_id, "app_key": settings.adzuna_app_key,
                    "results_per_page": 50, "category": "it-jobs", "max_days_old": 7, "sort_by": "date", **extra,
                })
                if res.status_code in (401, 403, 429):  # bad key or allowance used up: don't retry
                    run.stopped = "rate_limited" if res.status_code == 429 else "auth"
                    return run
                res.raise_for_status()
                results = res.json().get("results", [])
                for j in results:
                    out.append(Posting("adzuna", str(j["id"]), j.get("redirect_url"), j.get("title"),
                                       (j.get("company") or {}).get("display_name"),
                                       (j.get("location") or {}).get("display_name"),
                                       html_to_text(j.get("description") or ""), _adzuna_time(j.get("created"))))
                if len(results) < 50:
                    break
    return run


def _clip(v: str | None, n: int) -> str | None:
    v = " ".join((v or "").split())
    return v[:n] or None


def save(db: Session, postings: list[Posting], board: tuple[str, str] | None = None) -> dict:
    """Insert new postings, refresh changed ones, close jobs the board no longer lists.
    `board` = (platform, token) for a full board listing; None for partial feeds like Adzuna."""
    now = datetime.now(timezone.utc)
    counts = {"new": 0, "updated": 0, "closed": 0}
    seen: set[str] = set()
    for p in postings:
        if p.source_id in seen:
            continue
        if p.description is None:  # known job, details not fetched: just mark it as still listed
            job = db.scalar(select(Job).where(Job.source == p.source, Job.source_id == p.source_id))
            if job is not None:
                seen.add(p.source_id)
                job.fetched_at, job.closed_at = now, None
            continue
        desc = p.description[:MAX_TEXT]
        if len(desc) < 50:
            continue
        seen.add(p.source_id)
        digest = description_hash(desc)
        job = db.scalar(select(Job).where(Job.source == p.source, Job.source_id == p.source_id))
        if job is None:
            job = Job(source=p.source, source_id=p.source_id, country="IN", analysis_status="new",
                      description=desc, description_hash=digest)
            db.add(job)
            counts["new"] += 1
        elif job.description_hash != digest:  # text changed: skills are read again on next open
            db.execute(delete(JobSkill).where(JobSkill.job_id == job.id))
            db.execute(delete(JobAnalysis).where(JobAnalysis.job_id == job.id))
            job.description, job.description_hash, job.analysis_status = desc, digest, "new"
            counts["updated"] += 1
        job.source_url = _clip(p.url, 1000)
        job.title, job.company, job.location = _clip(p.title, 300), _clip(p.company, 200), _clip(p.location, 200)
        if job.analysis_status == "new":  # once the LLM has read it, keep its experience estimate
            info = experience.detect(job.title or "", desc)
            job.experience_min_years, job.experience_max_years = info.min_years, info.max_years
            job.experience_label, job.fit_warning = info.label, info.fit_warning
        # Never in the future: Adzuna India sends IST times marked as UTC, which put its jobs above all others.
        posted = min(p.posted_at, now) if p.posted_at is not None and p.posted_at.tzinfo else p.posted_at
        job.posted_at, job.fetched_at, job.closed_at = posted, now, None
    db.flush()

    if board is not None and board[0] in PARTIAL_LISTINGS:
        platform, token = board
        stale = update(Job).where(Job.source == platform, Job.source_id.like(f"{token}:%"),
                                  Job.closed_at.is_(None), Job.fetched_at < now - ADZUNA_CLOSE_AFTER)
    elif board is not None:
        platform, token = board
        stale = update(Job).where(Job.source == platform, Job.source_id.like(f"{token}:%"),
                                  Job.closed_at.is_(None), Job.source_id.not_in(seen or {""}))
    else:
        stale = update(Job).where(Job.source == "adzuna", Job.closed_at.is_(None),
                                  Job.fetched_at < now - ADZUNA_CLOSE_AFTER)
    counts["closed"] = db.execute(stale.values(closed_at=now).execution_options(synchronize_session=False)).rowcount
    db.commit()
    return counts


# ---- worker tasks -------------------------------------------------------------------------

def adzuna_enabled(s: Settings) -> bool:
    return bool(s.adzuna_app_id and s.adzuna_app_key)


def fetch_all_task(payload: dict, db: Session) -> dict:
    """Fan out: one task per board, so a failing board doesn't stop the others."""
    # Adzuna jobs not seen for 3 weeks are closed, even while Adzuna fetching is paused.
    db.execute(update(Job).where(Job.source == "adzuna", Job.closed_at.is_(None),
                                 Job.fetched_at < datetime.now(timezone.utc) - ADZUNA_CLOSE_AFTER)
               .values(closed_at=datetime.now(timezone.utc)).execution_options(synchronize_session=False))
    db.commit()
    for platform, token, company in BOARDS:
        job_queue.enqueue(db, "fetch_board", {"platform": platform, "token": token, "company": company})
    s = get_settings()
    adzuna = adzuna_enabled(s) and _since_last(db, "fetch_adzuna") >= timedelta(hours=s.adzuna_interval_hours)
    if adzuna:
        job_queue.enqueue(db, "fetch_adzuna", {})
    return {"boards": len(BOARDS), "adzuna": adzuna}


def _since_last(db: Session, task_type: str) -> timedelta:
    last = db.scalar(select(BackgroundJob.created_at).where(BackgroundJob.type == task_type)
                     .order_by(BackgroundJob.created_at.desc()).limit(1))
    if last is None:
        return timedelta.max
    if last.tzinfo is None:  # SQLite (tests) returns naive datetimes
        last = last.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - last


def adzuna_calls_this_month(db: Session) -> int:
    start = datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    results = db.scalars(select(BackgroundJob.result).where(BackgroundJob.type == "fetch_adzuna",
                                                           BackgroundJob.created_at >= start))
    return sum(int((r or {}).get("calls", 0)) for r in results)


def fetch_board_task(payload: dict, db: Session) -> dict:
    platform, token = payload["platform"], payload["token"]
    known = None
    if platform in DETAIL_PLATFORMS:
        known = set(db.scalars(select(Job.source_id).where(Job.source == platform, Job.source_id.like(f"{token}:%"))))
    postings = fetch_board(platform, token, payload["company"], known=known)
    counts = save(db, postings, board=(payload["platform"], payload["token"]))
    log.info("fetched %s/%s: %s", payload["platform"], payload["token"], counts)
    return counts


def fetch_adzuna_task(payload: dict, db: Session) -> dict:
    s = get_settings()
    left = s.adzuna_max_calls_per_month - adzuna_calls_this_month(db)
    if left <= 0:
        log.info("adzuna skipped: monthly call cap reached")
        return {"calls": 0, "stopped": "monthly_cap"}
    run = fetch_adzuna(s, max_calls=left)
    counts = save(db, run.postings) if run.postings else {"new": 0, "updated": 0, "closed": 0}
    result = {**counts, "calls": run.calls, "stopped": run.stopped}
    log.info("fetched adzuna: %s", result)
    return result


def schedule_if_due(db: Session, settings: Settings | None = None) -> bool:
    """Called by the worker loop: queue a full fetch every JOB_FETCH_INTERVAL_HOURS."""
    s = settings or get_settings()
    if not s.job_fetch_enabled:
        return False
    since = datetime.now(timezone.utc) - timedelta(hours=s.job_fetch_interval_hours)
    recent = db.scalar(select(BackgroundJob.id).where(BackgroundJob.type == "fetch_jobs",
                                                      BackgroundJob.created_at >= since).limit(1))
    if recent is not None:
        return False
    job_queue.enqueue(db, "fetch_jobs", {})
    return True
