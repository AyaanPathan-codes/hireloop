"""Step 4b: job feed from company boards and Adzuna; India filter, updates, closing, lazy skill reading."""
import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.core.config import Settings
from app.models import BackgroundJob, Job
from app.services import job_fetcher, job_queue, llm
from app.services.job_fetcher import Posting, fetch_adzuna, fetch_board, save, schedule_if_due
from app.workers.tasks import HANDLERS

DESC = "<p>Build payment APIs with Python and SQL.</p><p>Freshers welcome, 0-1 years of experience.</p>"


def routes(table):
    return httpx.MockTransport(lambda req: httpx.Response(200, json=table[str(req.url).split("?")[0]]))


def test_greenhouse_keeps_only_india_jobs():
    t = routes({"https://boards-api.greenhouse.io/v1/boards/acme/jobs": {"jobs": [
        {"id": 1, "title": "SDE 1", "location": {"name": "Bengaluru, India"}, "absolute_url": "https://x/1",
         "content": DESC.replace("<", "&lt;").replace(">", "&gt;"), "first_published": "2026-12-01T10:00:00Z"},
        {"id": 2, "title": "SDE 1", "location": {"name": "Dublin, Ireland"}, "content": "x"},
        {"id": 3, "title": "SDE", "location": {"name": "Remote"}, "content": "x"},
    ]}})
    jobs = fetch_board("greenhouse", "acme", "Acme", transport=t)
    assert [(j.source_id, j.company, j.location) for j in jobs] == [("acme:1", "Acme", "Bengaluru, India")]
    assert "Build payment APIs" in jobs[0].description and jobs[0].posted_at.year == 2026


def test_lever_and_ashby():
    lever = routes({"https://api.lever.co/v0/postings/acme": [
        {"id": "a", "text": "Backend Intern", "categories": {"location": "Pune"}, "hostedUrl": "https://l/a",
         "descriptionPlain": "Build APIs. " * 10, "lists": [{"text": "You have", "content": "<li>Python</li>"}],
         "createdAt": 1764000000000},
        {"id": "b", "text": "SDE", "categories": {"location": "London"}, "descriptionPlain": "x"}]})
    jobs = fetch_board("lever", "acme", "Acme", transport=lever)
    assert [j.title for j in jobs] == ["Backend Intern"] and "- Python" in jobs[0].description

    ashby = routes({"https://api.ashbyhq.com/posting-api/job-board/acme": {"jobs": [
        {"id": "x", "title": "ML Engineer", "location": "San Francisco",
         "secondaryLocations": [{"location": "Bengaluru"}], "descriptionPlain": "Train models. " * 10},
        {"id": "y", "title": "Hidden", "location": "Pune", "isListed": False, "descriptionPlain": "x" * 100}]}})
    jobs = fetch_board("ashby", "acme", "Acme", transport=ashby)
    assert [(j.title, j.location) for j in jobs] == [("ML Engineer", "Bengaluru")]


def test_adzuna_pages(monkeypatch):
    pages = []

    def handler(req):
        pages.append(req.url.path.rsplit("/", 1)[-1])
        n = 50 if len(pages) == 1 else 3
        return httpx.Response(200, json={"results": [
            {"id": f"{len(pages)}-{i}", "title": "Java Developer", "company": {"display_name": "Infy"},
             "location": {"display_name": "Pune, Maharashtra"}, "description": "Java, Spring Boot. " * 5,
             "redirect_url": "https://adzuna/x", "created": "2026-12-04T08:00:00Z"} for i in range(n)]})
    s = Settings(adzuna_app_id="id", adzuna_app_key="key", adzuna_pages=4)
    monkeypatch.setattr(job_fetcher, "ADZUNA_SEARCHES", [{}])
    run = fetch_adzuna(s, transport=httpx.MockTransport(handler))
    assert len(run.postings) == 53 and pages == ["1", "2"] and run.calls == 2  # stops at the first short page
    assert run.postings[0].posted_at == datetime(2026, 12, 4, 2, 30, tzinfo=timezone.utc)  # "08:00Z" is IST


def test_posted_date_never_in_the_future(db_session):
    db = db_session()
    later = datetime.now(timezone.utc) + timedelta(hours=5)
    save(db, [Posting("greenhouse", "acme:9", "https://x/9", "SDE", "Acme", "Pune, India", "Java. " * 20, later)],
         board=("greenhouse", "acme"))
    job = db.query(Job).filter_by(source_id="acme:9").one()
    assert job.posted_at.replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc)


def full_page(req):
    return httpx.Response(200, json={"results": [
        {"id": f"{req.url.path}-{i}", "title": "Java Developer", "description": "Java, Spring Boot. " * 5}
        for i in range(50)]})


def test_adzuna_never_exceeds_max_calls():
    s = Settings(adzuna_app_id="id", adzuna_app_key="key", adzuna_pages=5)
    run = fetch_adzuna(s, transport=httpx.MockTransport(full_page), max_calls=3)
    assert (run.calls, run.stopped, len(run.postings)) == (3, "budget", 150)


@pytest.mark.parametrize("status,reason", [(429, "rate_limited"), (401, "auth")])
def test_adzuna_stops_without_retry_on_limit_or_bad_key(status, reason):
    s = Settings(adzuna_app_id="id", adzuna_app_key="key", adzuna_pages=5)
    run = fetch_adzuna(s, transport=httpx.MockTransport(lambda req: httpx.Response(status)))
    assert (run.calls, run.stopped, run.postings) == (1, reason, [])


def test_adzuna_monthly_cap_and_daily_interval(db_session, monkeypatch):
    s = Settings(adzuna_app_id="id", adzuna_app_key="key", adzuna_pages=2, adzuna_max_calls_per_month=5)
    monkeypatch.setattr(job_fetcher, "get_settings", lambda: s)
    calls = []
    monkeypatch.setattr(job_fetcher, "fetch_adzuna", lambda st, max_calls=None: calls.append(max_calls) or
                        job_fetcher.AdzunaRun([], min(4, max_calls), "budget" if max_calls < 4 else None))
    monkeypatch.setattr(job_fetcher, "BOARDS", [])
    db = db_session()

    assert job_fetcher.fetch_all_task({}, db)["adzuna"] is True
    assert job_fetcher.fetch_all_task({}, db)["adzuna"] is False  # once a day
    job_queue.run_one(db, HANDLERS)  # uses 4 of 5
    job_queue.enqueue(db, "fetch_adzuna", {})
    job_queue.run_one(db, HANDLERS)  # only 1 left
    job_queue.enqueue(db, "fetch_adzuna", {})
    job_queue.run_one(db, HANDLERS)  # cap reached: no call at all
    assert calls == [5, 1] and job_fetcher.adzuna_calls_this_month(db) == 5


def posting(i, desc="Backend Engineer, Python and SQL. Freshers welcome, 0-1 years of experience.", title="Backend Engineer"):
    return Posting("greenhouse", f"acme:{i}", f"https://x/{i}", title, "Acme", "Pune, India", desc, None)


def test_save_inserts_updates_and_closes(db_session):
    db = db_session()
    assert save(db, [posting(1), posting(2)], board=("greenhouse", "acme")) == {"new": 2, "updated": 0, "closed": 0}
    job = db.query(Job).filter_by(source_id="acme:1").one()
    assert (job.analysis_status, job.experience_label, job.created_by) == ("new", "fresher", None)

    job.analysis_status = "ready"
    db.commit()
    counts = save(db, [posting(1, desc="Senior Backend Engineer. 6+ years of experience with Python.")],
                  board=("greenhouse", "acme"))
    assert counts == {"new": 0, "updated": 1, "closed": 1}
    db.expire_all()
    job = db.query(Job).filter_by(source_id="acme:1").one()
    assert job.analysis_status == "new" and job.experience_label == "senior"
    assert db.query(Job).filter_by(source_id="acme:2").one().closed_at is not None

    save(db, [posting(2)], board=("greenhouse", "acme"))  # listed again: reopened
    db.expire_all()
    assert db.query(Job).filter_by(source_id="acme:2").one().closed_at is None


def test_other_boards_are_not_closed(db_session):
    db = db_session()
    save(db, [posting(1)], board=("greenhouse", "acme"))
    save(db, [], board=("greenhouse", "beta"))
    db.expire_all()
    assert db.query(Job).filter_by(source_id="acme:1").one().closed_at is None


def test_feed_jobs_listed_for_everyone_and_skills_read_on_open(client, auth, db_session, monkeypatch):
    calls = []
    monkeypatch.setattr(llm, "generate", lambda name, schema, text: calls.append(name) or schema.model_validate(
        {"title": "Backend Engineer", "skills": [{"name": "Python", "importance": "required"}]}))
    save(db_session(), [posting(1)], board=("greenhouse", "acme"))

    items = client.get("/api/v1/jobs", headers=auth).json()["items"]
    assert len(items) == 1 and items[0]["analysis_status"] == "new" and items[0]["fit"] is None
    assert not job_queue.run_one(db_session(), HANDLERS) and calls == []  # listing doesn't spend AI calls

    jid = items[0]["id"]
    assert client.get(f"/api/v1/jobs/{jid}", headers=auth).json()["analysis_status"] == "pending"
    job_queue.run_one(db_session(), HANDLERS)
    job = client.get(f"/api/v1/jobs/{jid}", headers=auth).json()
    assert job["analysis_status"] == "ready" and calls == ["extract_job"]
    assert job["editable"] is False
    assert client.patch(f"/api/v1/jobs/{jid}", json={"title": "x"}, headers=auth).status_code == 404


def test_closed_jobs_hidden_from_list_but_open_by_link(client, auth, db_session):
    db = db_session()
    save(db, [posting(1)], board=("greenhouse", "acme"))
    jid = str(db.query(Job).one().id)
    save(db, [], board=("greenhouse", "acme"))
    assert client.get("/api/v1/jobs", headers=auth).json()["items"] == []
    assert client.get(f"/api/v1/jobs/{jid}", headers=auth).json()["closed"] is True


def test_source_filter(client, auth, db_session):
    save(db_session(), [posting(1)], board=("greenhouse", "acme"))
    client.post("/api/v1/jobs/manual", headers=auth, json={"description": "Data Analyst at Beta. SQL, Excel. 0-1 years. " * 2})
    names = lambda src: [j["source"] for j in client.get("/api/v1/jobs", params={"source": src}, headers=auth).json()["items"]]
    assert names("mine") == ["manual"] and names("feed") == ["greenhouse"]
    assert client.get("/api/v1/jobs", params={"source": "x"}, headers=auth).status_code == 422


def test_schedule_once_per_interval(db_session):
    db = db_session()
    on = Settings(job_fetch_enabled=True, job_fetch_interval_hours=6)
    assert schedule_if_due(db, on) is True
    assert schedule_if_due(db, on) is False
    assert schedule_if_due(db, Settings(job_fetch_enabled=False)) is False
    assert db.query(BackgroundJob).filter_by(type="fetch_jobs").count() == 1


def test_fetch_all_fans_out(db_session, monkeypatch):
    monkeypatch.setattr(job_fetcher, "BOARDS", [("lever", "a", "A"), ("greenhouse", "b", "B")])
    db = db_session()
    assert job_fetcher.fetch_all_task({}, db) == {"boards": 2, "adzuna": False}
    assert sorted(j.payload["token"] for j in db.query(BackgroundJob).filter_by(type="fetch_board")) == ["a", "b"]


@pytest.mark.parametrize("loc,ok", [("Bengaluru, Karnataka", True), ("Remote - India", True), ("Gurugram", True),
                                    ("Remote", False), ("Indianapolis, IN", False), ("San Francisco", False)])
def test_india_filter(loc, ok):
    assert job_fetcher.in_india(loc) is ok


def test_internship_filter(client, auth, db_session):
    save(db_session(), [posting(1, title="Backend Intern"), posting(2, title="Backend Engineer")], board=("greenhouse", "acme"))
    items = client.get("/api/v1/jobs", params={"internship": "true"}, headers=auth).json()["items"]
    assert [j["title"] for j in items] == ["Backend Intern"]


def test_smartrecruiters_fetches_details_only_for_new_jobs():
    hits = []

    def handler(req):
        hits.append(req.url.path)
        if req.url.path.endswith("/postings"):
            return httpx.Response(200, json={"totalFound": 2, "content": [
                {"id": "1", "name": "Graduate Engineer Trainee", "location": {"city": "Bengaluru"}, "releasedDate": "2026-12-03T00:00:00Z"},
                {"id": "2", "name": "Data Analyst", "location": {"city": "Pune"}}]})
        return httpx.Response(200, json={"postingUrl": "https://jobs.sr/2", "jobAd": {"sections": {
            "jobDescription": {"text": "<p>Analyse data with SQL and Python. Freshers welcome.</p>"}}}})
    jobs = fetch_board("smartrecruiters", "Acme", "Acme", transport=httpx.MockTransport(handler),
                       known={"Acme:1"}, pause=0)
    assert [(j.source_id, j.description is None) for j in jobs] == [("Acme:1", True), ("Acme:2", False)]
    assert hits == ["/v1/companies/Acme/postings", "/v1/companies/Acme/postings/2"]
    assert jobs[1].location == "Pune, India" and "SQL and Python" in jobs[1].description


def test_workday_keeps_india_and_caps_detail_calls(monkeypatch):
    from app.services import job_sources
    monkeypatch.setitem(job_sources.WORKDAY_SITES, "acme", ("acme.wd1.myworkdayjobs.com", "Ext"))
    monkeypatch.setattr(job_fetcher, "WD_MAX_NEW", 2)

    def handler(req):
        if req.method == "POST" and json.loads(req.content)["limit"] == 1:  # facet lookup
            return httpx.Response(200, json={"facets": [{"facetParameter": "locations", "values": [
                {"descriptor": "Locations in India", "values": [{"descriptor": "India", "id": "in123"}]}]}]})
        if req.method == "POST":
            assert json.loads(req.content)["appliedFacets"] == {"locations": ["in123"]}
            return httpx.Response(200, json={"total": 3, "jobPostings": [
                {"title": f"SWE {i}", "externalPath": f"/job/x/SWE_{i}", "locationsText": "2 Locations"} for i in range(3)]})
        i = req.url.path.rsplit("_", 1)[-1]
        loc = "India - Hyderabad" if i == "0" else "USA - Austin"
        return httpx.Response(200, json={"jobPostingInfo": {"title": f"SWE {i}", "location": loc,
                                                            "jobDescription": "<p>Build things. " * 10 + "</p>"}})
    jobs = fetch_board("workday", "acme", "Acme", transport=httpx.MockTransport(handler), pause=0)
    assert [(j.title, j.location) for j in jobs] == [("SWE 0", "India - Hyderabad")]  # SWE 1 not India but counts; cap stops SWE 2


def test_known_job_is_kept_open_without_refetching(db_session):
    db = db_session()
    save(db, [Posting("smartrecruiters", "Acme:1", "u", "T", "Acme", "Pune, India", "Data analyst role. " * 5, None)],
         board=("smartrecruiters", "Acme"))
    counts = save(db, [Posting("smartrecruiters", "Acme:1", None, "T", "Acme", "Pune, India", None, None)],
                  board=("smartrecruiters", "Acme"))
    assert counts == {"new": 0, "updated": 0, "closed": 0}
    assert db.query(Job).one().description.startswith("Data analyst")


def test_city_and_freshness_filters(client, auth, db_session):
    from datetime import datetime, timedelta, timezone
    db = db_session()
    now = datetime.now(timezone.utc)
    save(db, [Posting("greenhouse", "a:1", "u", "SDE", "A", "Bangalore, Karnataka", "Backend role, Python. " * 4, now - timedelta(days=1)),
              Posting("greenhouse", "a:2", "u", "SDE", "A", "Gurugram, Haryana", "Backend role, Java. " * 4, now - timedelta(days=10)),
              Posting("greenhouse", "a:3", "u", "SDE", "A", "Pune, India", "Backend role, Go. " * 4, now - timedelta(days=40))],
         board=("greenhouse", "a"))
    locs = lambda **p: sorted(j["location"] for j in client.get("/api/v1/jobs", params=p, headers=auth).json()["items"])
    assert locs(city="bengaluru") == ["Bangalore, Karnataka"]
    assert locs(city="delhi-ncr") == ["Gurugram, Haryana"]
    assert locs(posted_within=7) == ["Bangalore, Karnataka"]
    assert locs(posted_within=30) == ["Bangalore, Karnataka", "Gurugram, Haryana"]
    assert client.get("/api/v1/jobs", params={"posted_within": 500}, headers=auth).status_code == 422


def test_adzuna_ranked_lower_and_hidden_when_a_board_has_the_same_job(client, auth, db_session):
    db = db_session()
    now = datetime.now(timezone.utc)
    desc = "Java developer, 0-1 years. Spring Boot and SQL. " * 3
    save(db, [Posting("adzuna", "a1", "https://adzuna/1", "Backend Intern", "Acme", "Pune, India", desc, now),
              Posting("adzuna", "a2", "https://adzuna/2", "Java Developer", "Zebra", "Pune, India", desc, now)])
    save(db, [Posting("greenhouse", "beta:1", "https://x/1", "SDE 1", "Beta", "Pune, India", desc,
                      now - timedelta(days=1)),
              Posting("greenhouse", "zebra:1", "https://x/2", "Java developer", "ZEBRA", "Pune, India", desc,
                      now - timedelta(days=5))], board=("greenhouse", "beta"))
    page = client.get("/api/v1/jobs", headers=auth).json()
    got = [(j["source"], j["company"]) for j in page["items"]]
    # Adzuna "today" ranks below the board job from yesterday; Zebra's Adzuna copy is hidden
    assert got == [("greenhouse", "Beta"), ("adzuna", "Acme"), ("greenhouse", "ZEBRA")]
    assert page["total"] == 3
