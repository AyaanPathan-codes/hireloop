"""Step 2b: link check (SSRF-safe), job queue with retries, check-links endpoints."""
import httpx

from app.services import job_queue
from app.services.link_check import check_links
from app.workers.tasks import HANDLERS

PUBLIC = lambda host: host != "internal.example"  # noqa: E731  (fake DNS: everything public but one)


def transport(routes: dict):
    def handler(req: httpx.Request):
        status, headers = routes.get(str(req.url), (404, {}))
        return httpx.Response(status, headers=headers)
    return httpx.MockTransport(handler)


def test_ok_broken_and_mailto():
    t = transport({"https://good.example/": (200, {}), "https://bad.example/": (404, {})})
    res = check_links(["https://good.example/", "https://bad.example/", "mailto:a@b.com"], t, PUBLIC)
    assert [r["ok"] for r in res] == [True, False, True]
    assert res[1]["status"] == 404


def test_follows_redirects():
    t = transport({"https://a.example/": (301, {"location": "https://b.example/"}),
                   "https://b.example/": (200, {})})
    assert check_links(["https://a.example/"], t, PUBLIC)[0]["ok"] is True


def test_blocks_private_addresses_and_redirects_to_them():
    t = transport({"https://a.example/": (302, {"location": "http://internal.example/admin"}),
                   "http://internal.example/admin": (200, {})})
    direct, via_redirect = check_links(["http://internal.example/admin", "https://a.example/"], t, PUBLIC)
    assert not direct["ok"] and "not public" in direct["note"]
    assert not via_redirect["ok"]


def test_real_resolver_blocks_localhost():
    res = check_links(["http://127.0.0.1:8000/api/v1/health"])
    assert res[0]["ok"] is False and "not public" in res[0]["note"]


def test_linkedin_is_not_fetched():
    res = check_links(["https://www.linkedin.com/in/someone"], transport({}), PUBLIC)
    assert res[0]["ok"] is True and res[0]["status"] is None


def test_queue_runs_and_retries(db_session):
    db = db_session()
    calls = {"n": 0}

    def flaky(payload, _db):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("boom")
        return {"ok": True}

    job = job_queue.enqueue(db, "flaky", {})
    assert job_queue.run_one(db, {"flaky": flaky})
    db.refresh(job)
    assert job.status == "queued" and job.attempts == 1 and "boom" in job.last_error
    assert job_queue.run_one(db, {"flaky": flaky}) is False  # backoff: not due yet
    job.run_after = job.created_at  # make it due again
    db.commit()
    assert job_queue.run_one(db, {"flaky": flaky})
    db.refresh(job)
    assert job.status == "done" and job.result == {"ok": True}


def test_queue_gives_up_after_max_attempts(db_session):
    db = db_session()
    job = job_queue.enqueue(db, "nope", {})  # no handler
    for _ in range(job_queue.MAX_ATTEMPTS):
        job.run_after = job.created_at
        db.commit()
        job_queue.run_one(db, {})
        db.refresh(job)
    assert job.status == "failed"


def test_check_links_endpoint_flow(client, auth, make_token, db_session, monkeypatch):
    profile = {"links": [{"label": "GitHub", "url": "https://github.com/x"}],
               "projects": [{"name": "P", "links": [{"label": "Live demo", "url": "https://demo.example"}]}]}
    client.put("/api/v1/profile", json=profile, headers=auth)
    res = client.post("/api/v1/profile/check-links", headers=auth)
    assert res.status_code == 202
    job_id = res.json()["job_id"]
    assert res.json()["status"] == "queued"

    seen = {}
    monkeypatch.setitem(HANDLERS, "check_links", lambda p, _db: seen.update(p) or
                        {"links": [{"url": u, "ok": True, "status": 200, "note": None} for u in p["urls"]]})
    job_queue.run_one(db_session(), HANDLERS)
    assert seen["urls"] == ["https://github.com/x", "https://demo.example"]

    body = client.get(f"/api/v1/profile/check-links/{job_id}", headers=auth).json()
    assert body["status"] == "done" and len(body["links"]) == 2

    other = {"Authorization": f"Bearer {make_token(sub='99999999-2222-3333-4444-555555555555')}"}
    assert client.get(f"/api/v1/profile/check-links/{job_id}", headers=other).status_code == 404
