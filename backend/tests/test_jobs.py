"""Step 4: paste a job, extract skills, fit labels, search, privacy of pasted jobs."""
import pytest

from app.schemas.job import ExtractedJob
from app.services import fit, job_queue, llm
from app.workers.tasks import HANDLERS

OTHER = "99999999-2222-3333-4444-555555555555"
JD = ("We are hiring a Backend Engineer at Acme in Pune. Freshers welcome, 0-1 years of experience. "
      "Must know Python, FastAPI and SQL. Docker is good to have.")
EXTRACTED = {"title": "Backend Engineer", "company": "Acme", "location": "Pune",
             "skills": [{"name": "Python", "importance": "required"}, {"name": "FastAPI", "importance": "required"},
                        {"name": "SQL", "importance": "required"}, {"name": "Docker", "importance": "nice_to_have"},
                        {"name": "python", "importance": "nice_to_have"}],
             "experience_min_years": 3, "experience_max_years": 5}


@pytest.fixture
def fake_llm(monkeypatch):
    out = {"value": EXTRACTED}
    monkeypatch.setattr(llm, "generate", lambda name, schema, text: schema.model_validate(out["value"]))
    return out


def paste(client, headers, **extra):
    return client.post("/api/v1/jobs/manual", json={"description": JD, **extra}, headers=headers)


def test_paste_extract_and_fit(client, auth, db_session, fake_llm):
    client.put("/api/v1/profile", json={"years_experience": 0, "skills": ["Python", "SQL", "React"]}, headers=auth)
    res = paste(client, auth)
    assert res.status_code == 201
    job = res.json()
    assert job["analysis_status"] == "pending" and job["fit"] is None
    assert job["experience_label"] == "fresher"  # rules already ran

    job_queue.run_one(db_session(), HANDLERS)
    job = client.get(f"/api/v1/jobs/{job['id']}", headers=auth).json()
    assert job["analysis_status"] == "ready"
    assert (job["title"], job["company"], job["location"]) == ("Backend Engineer", "Acme", "Pune")
    assert job["experience_label"] == "fresher"  # rules win over the LLM's "3-5 years"
    skills = {s["name"]: (s["importance"], s["have"]) for s in job["skills"]}
    assert skills == {"FastAPI": ("required", False), "Python": ("required", True),
                      "SQL": ("required", True), "Docker": ("nice_to_have", False)}
    assert job["fit"]["label"] == fit.GOOD  # 2 of 3 required, no years needed
    assert job["fit"]["missing"] == ["FastAPI"]


def test_llm_experience_used_only_when_post_is_vague(client, auth, db_session, fake_llm):
    vague = "Acme is hiring a Software Engineer to build APIs with Python and SQL for our payments team."
    jid = client.post("/api/v1/jobs/manual", json={"description": vague}, headers=auth).json()["id"]
    job_queue.run_one(db_session(), HANDLERS)
    job = client.get(f"/api/v1/jobs/{jid}", headers=auth).json()
    assert job["experience_label"] == "mid" and float(job["experience_min_years"]) == 3


def test_same_paste_twice_is_one_job(client, auth, fake_llm):
    assert paste(client, auth).json()["id"] == paste(client, auth).json()["id"]


def test_pasted_jobs_are_private(client, auth, make_token, fake_llm):
    jid = paste(client, auth).json()["id"]
    other = {"Authorization": f"Bearer {make_token(sub=OTHER)}"}
    assert client.get(f"/api/v1/jobs/{jid}", headers=other).status_code == 404
    assert client.get("/api/v1/jobs", headers=other).json()["items"] == []
    assert [j["id"] for j in client.get("/api/v1/jobs", headers=auth).json()["items"]] == [jid]


def test_search_and_filters(client, auth, fake_llm):
    paste(client, auth)
    paste(client, auth, description="Senior Data Scientist, 8+ years of experience with Spark and ML at Beta Corp.",
          location="Bengaluru")
    titles = lambda **p: [j["experience_label"] for j in client.get("/api/v1/jobs", params=p, headers=auth).json()["items"]]
    assert sorted(titles()) == ["fresher", "senior"]
    assert titles(level="senior") == ["senior"]
    assert titles(q="spark") == ["senior"]
    assert titles(location="benga") == ["senior"]


def test_paste_validation(client, auth):
    assert client.post("/api/v1/jobs/manual", json={"description": "too short"}, headers=auth).status_code == 422
    big = {"description": "x" * 20_001}
    assert client.post("/api/v1/jobs/manual", json=big, headers=auth).status_code == 422
    bad = {"description": JD, "source_url": "javascript:alert(1)"}
    assert client.post("/api/v1/jobs/manual", json=bad, headers=auth).status_code == 422


def test_extraction_failure_and_retry_on_repaste(client, auth, db_session, monkeypatch):
    def boom(*a, **k):
        raise llm.LLMError("down")
    monkeypatch.setattr(llm, "generate", boom)
    jid = paste(client, auth).json()["id"]
    job_queue.run_one(db_session(), HANDLERS)
    assert client.get(f"/api/v1/jobs/{jid}", headers=auth).json()["analysis_status"] == "failed"
    assert paste(client, auth).json()["analysis_status"] == "pending"  # pasting again retries


@pytest.mark.parametrize("years,job_min,have,total,label", [
    (0, 0, 3, 3, fit.GOOD), (0, None, 2, 3, fit.GOOD), (0, 1, 2, 3, fit.STRETCH),
    (0, 2, 1, 3, fit.STRETCH), (0, 3, 3, 3, fit.NOT_YET), (1, 0, 0, 4, fit.NOT_YET), (None, 0, 0, 0, fit.UNKNOWN),
])
def test_fit_rules(years, job_min, have, total, label):
    required = [[(f"S{i}", "have" if i < have else "gap")] for i in range(total)]
    assert fit.compute(years, job_min, required).label == label


def test_skills_to_confirm_count_half():
    f = fit.compute(0, 0, [[("A", "have")], [("B", "ask")], [("C", "ask")], [("D", "gap")]])
    assert (f.have, f.ask, f.missing) == (["A"], ["B", "C"], ["D"])
    assert f.reasons[-1] == "You have 1 of 4 required skills; 2 more to confirm."
    assert f.label == fit.STRETCH  # (1 + 0.5*2) / 4 = 0.5


def test_alternatives_count_as_one_requirement(client, auth, db_session, fake_llm):
    fake_llm["value"] = {"title": "SDE 1", "skills": [
        {"name": "Java", "importance": "required", "alternatives": ["Go"]},
        {"name": "MySQL", "importance": "required", "alternatives": ["PostgreSQL"]},
        {"name": "Docker", "importance": "required"}]}
    client.put("/api/v1/profile", json={"years_experience": 0, "skills": ["Java", "PostgreSQL"]}, headers=auth)
    jid = paste(client, auth).json()["id"]
    job_queue.run_one(db_session(), HANDLERS)
    job = client.get(f"/api/v1/jobs/{jid}", headers=auth).json()
    assert job["fit"]["reasons"][-1] == "You have 2 of 3 required skills."
    assert job["fit"]["missing"] == ["Docker"] and job["fit"]["label"] == fit.GOOD
    groups = {s["name"]: s["alt_group"] for s in job["skills"]}
    assert groups["Java"] == groups["Go"] is not None and groups["Docker"] is None


def test_missing_alternatives_are_shown_together():
    f = fit.compute(0, 0, [[("Java", "gap"), ("Go", "gap")]])
    assert f.missing == ["Java or Go"]


def test_first_line_title_fallback():
    from app.services.jobs import first_line_title
    assert first_line_title("Software Development Engineer - 1 | Razorpay | Bengaluru\nAbout") == "Software Development Engineer - 1"
    assert first_line_title("\n  Backend Intern\nWe are...") == "Backend Intern"
    assert first_line_title("We are a fast-growing fintech company hiring engineers across many teams in India.") is None


def _groq(responses):
    from app.core.config import Settings
    import httpx
    it = iter(responses)
    t = httpx.MockTransport(lambda req: next(it))
    s = Settings(llm_provider="openai_compat", llm_base_url="https://x/v1", llm_api_key="k", llm_model="m")
    return t, s


def test_short_rate_limit_is_waited_out(monkeypatch):
    import httpx, json as _json, time
    monkeypatch.setattr(time, "sleep", lambda s: None)
    ok = httpx.Response(200, json={"choices": [{"message": {"content": _json.dumps(EXTRACTED)}}]})
    t, s = _groq([httpx.Response(429, headers={"retry-after": "3"}, json={"error": {"code": "rate_limit_exceeded"}}), ok])
    assert llm.generate("extract_job", ExtractedJob, "x", settings=s, transport=t).company == "Acme"


def test_long_rate_limit_is_retryable():
    import httpx
    t, s = _groq([httpx.Response(429, headers={"retry-after": "120"}, json={"error": {"code": "rate_limit_exceeded"}})])
    with pytest.raises(llm.LLMError) as e:
        llm.generate("extract_job", ExtractedJob, "x", settings=s, transport=t)
    assert e.value.retryable
    t, s = _groq([httpx.Response(401, json={"error": {"code": "invalid_api_key"}})])
    with pytest.raises(llm.LLMError) as e:
        llm.generate("extract_job", ExtractedJob, "x", settings=s, transport=t)
    assert not e.value.retryable


def test_rate_limited_job_retries_then_fails_on_last_attempt(client, auth, db_session, monkeypatch):
    from datetime import datetime, timedelta, timezone
    from app.models import BackgroundJob

    def busy(*a, **k):
        raise llm.LLMError("busy", retryable=True)
    monkeypatch.setattr(llm, "generate", busy)
    jid = paste(client, auth).json()["id"]
    db = db_session()
    for attempt in range(1, job_queue.MAX_ATTEMPTS + 1):
        job_queue.run_one(db, HANDLERS)
        status = client.get(f"/api/v1/jobs/{jid}", headers=auth).json()["analysis_status"]
        assert status == ("failed" if attempt == job_queue.MAX_ATTEMPTS else "pending")
        for bj in db.query(BackgroundJob).all():  # skip the backoff wait
            bj.run_after = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()


def test_edit_title_company_city(client, auth, make_token, fake_llm):
    jid = paste(client, auth).json()["id"]
    res = client.patch(f"/api/v1/jobs/{jid}", json={"title": "  Senior Backend Engineer ", "location": ""}, headers=auth)
    assert res.status_code == 200
    job = res.json()
    assert job["title"] == "Senior Backend Engineer" and job["location"] is None and job["editable"]
    assert job["experience_label"] == "fresher"  # "0-1 years" in the text still wins over "Senior"
    other = {"Authorization": f"Bearer {make_token(sub=OTHER)}"}
    assert client.patch(f"/api/v1/jobs/{jid}", json={"title": "x"}, headers=other).status_code == 404


def test_post_with_no_skills_or_years_gets_no_fit_label():
    f = fit.compute(0, None, [])
    assert f.label == fit.UNKNOWN and f.reasons
    assert fit.compute(0, 0, []).label == fit.UNKNOWN  # years alone don't make a good fit
    assert fit.compute(0, 5, []).label == fit.NOT_YET


def test_match_score():
    assert fit.score(1.0, 0) == 100 and fit.score(0.0, 0) == 20
    assert fit.score(0.5, 3) == 40 and fit.score(None, 0) is None
    f = fit.compute(0, 0, [[("A", "have")], [("B", "ask")], [("C", "gap")], [("D", "have")]])
    assert f.score == round(100 * (0.8 * 2.5 / 4 + 0.2))  # 70
    assert fit.compute(0, None, []).score is None


def test_total_and_page_count(client, auth, fake_llm, monkeypatch):
    from app.services import jobs as jobs_svc
    monkeypatch.setattr(jobs_svc, "PAGE_SIZE", 2)
    for i in range(5):
        paste(client, auth, description=f"Job number {i}: Python developer, 0-1 years, Flask and SQL needed at Acme.")
    first = client.get("/api/v1/jobs", headers=auth).json()
    assert (first["total"], first["pages"], len(first["items"]), first["has_more"]) == (5, 3, 2, True)
    last = client.get("/api/v1/jobs", params={"page": 3}, headers=auth).json()
    assert (last["total"], len(last["items"]), last["has_more"]) == (5, 1, False)
    assert client.get("/api/v1/jobs", params={"q": "zzz"}, headers=auth).json()["total"] == 0
