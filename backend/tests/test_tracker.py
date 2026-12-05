"""Tracker (build step 7): cards on the board, follow-up dates, privacy, referral message checks (core rule 2)."""
from datetime import datetime, timedelta, timezone

import pytest

from app.schemas.job import ExtractedJob, SkillMatchResult
from app.services import llm
from tests.test_tailoring import JD, JOB, PROFILE, run_all


@pytest.fixture
def ai(monkeypatch):
    """Fake AI: jobs read as JOB; the referral draft comes from state["draft"] (or an error)."""
    state = {"draft": {"message": "Hi Priya, I'm Asha, a B.Tech student at VU Pune. I'm applying for the Backend "
                                  "Developer role at Acme and have built REST APIs with Java and Spring Boot. "
                                  "Would you be open to referring me? Thanks, Asha", "subject": None},
             "calls": []}

    def generate(name, schema, text):
        state["calls"].append(name)
        if schema is ExtractedJob:
            return schema.model_validate(JOB)
        if schema is SkillMatchResult:
            return schema.model_validate({"results": []})
        if isinstance(state["draft"], Exception):
            raise state["draft"]
        state["last_input"] = text
        return schema.model_validate(state["draft"])
    monkeypatch.setattr(llm, "generate", generate)
    return state


def job(client, auth, db_session):
    client.put("/api/v1/profile", json=PROFILE, headers=auth)
    jid = client.post("/api/v1/jobs/manual", json={"description": JD}, headers=auth).json()["id"]
    run_all(db_session)
    return jid


def test_save_job_then_move_it_along(client, auth, db_session, ai):
    jid = job(client, auth, db_session)
    r = client.post("/api/v1/applications", json={"job_id": jid}, headers=auth)
    assert r.status_code == 201
    a = r.json()
    assert (a["status"], a["company"], a["title"], a["applied_at"], a["follow_up_at"]) == (
        "saved", "Acme", "Backend Developer", None, None)
    again = client.post("/api/v1/applications", json={"job_id": jid}, headers=auth)
    assert again.status_code == 200 and again.json()["id"] == a["id"]  # one card per job

    applied = client.patch(f"/api/v1/applications/{a['id']}", json={"status": "applied"}, headers=auth).json()
    sent = datetime.fromisoformat(applied["applied_at"])
    assert abs((sent - datetime.now(timezone.utc)).total_seconds()) < 60
    assert datetime.fromisoformat(applied["follow_up_at"]) - sent == timedelta(days=7)
    assert applied["follow_up_due"] is False

    iv = client.patch(f"/api/v1/applications/{a['id']}", json={"status": "interview"}, headers=auth).json()
    assert iv["follow_up_at"] == applied["follow_up_at"]  # still worth chasing
    no = client.patch(f"/api/v1/applications/{a['id']}", json={"status": "rejected"}, headers=auth).json()
    assert no["follow_up_at"] is None and no["applied_at"] == applied["applied_at"]

    rows = client.get(f"/api/v1/applications?job_id={jid}", headers=auth).json()
    assert [x["id"] for x in rows] == [a["id"]]


def test_mark_applied_and_follow_up_due(client, auth, db_session, ai):
    jid = job(client, auth, db_session)
    a = client.post("/api/v1/applications", json={"job_id": jid}, headers=auth).json()
    m = client.post(f"/api/v1/applications/{a['id']}/mark-applied", headers=auth).json()
    assert m["status"] == "applied" and m["follow_up_at"]
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    due = client.patch(f"/api/v1/applications/{a['id']}", json={"follow_up_at": past}, headers=auth).json()
    assert due["follow_up_due"] is True
    cleared = client.patch(f"/api/v1/applications/{a['id']}", json={"follow_up_at": None, "notes": "Called HR"},
                           headers=auth).json()
    assert cleared["follow_up_at"] is None and cleared["follow_up_due"] is False and cleared["notes"] == "Called HR"


def test_typed_in_job(client, auth, ai):
    bad = client.post("/api/v1/applications", json={"company": "Zoho"}, headers=auth)
    assert bad.status_code == 422  # needs a title too
    js = client.post("/api/v1/applications", json={"company": "Zoho", "title": "SDE",
                                                   "job_url": "javascript:alert(1)"}, headers=auth)
    assert js.status_code == 422  # core rule 10
    a = client.post("/api/v1/applications", json={"company": "Zoho", "title": "Member Technical Staff",
                                                  "job_url": "https://careers.zohocorp.com/jobs/123",
                                                  "status": "applied"}, headers=auth).json()
    assert a["job_id"] is None and a["job_url"].startswith("https://") and a["follow_up_at"]
    two = client.post("/api/v1/applications", json={"company": "Zoho", "title": "QA"}, headers=auth)
    assert two.status_code == 201  # typed-in jobs aren't merged
    assert client.delete(f"/api/v1/applications/{a['id']}", headers=auth).status_code == 204
    assert len(client.get("/api/v1/applications", headers=auth).json()) == 1


def test_resume_link_and_privacy(client, auth, db_session, ai, make_token):
    jid = job(client, auth, db_session)
    a = client.post("/api/v1/applications", json={"job_id": jid}, headers=auth).json()
    fake_id = "00000000-0000-0000-0000-000000000001"
    r = client.post(f"/api/v1/applications/{a['id']}/mark-applied", json={"tailored_resume_id": fake_id},
                    headers=auth)
    assert r.status_code == 404  # only your own tailored resumes

    other = {"Authorization": f"Bearer {make_token('99999999-2222-3333-4444-555555555555', 'b@x.com')}"}
    assert client.get("/api/v1/applications", headers=other).json() == []
    assert client.patch(f"/api/v1/applications/{a['id']}", json={"status": "offer"}, headers=other).status_code == 404
    assert client.delete(f"/api/v1/applications/{a['id']}", headers=other).status_code == 404
    assert client.post("/api/v1/applications", json={"job_id": jid}, headers=other).status_code == 404  # their paste
    assert client.get("/api/v1/applications").status_code == 401


def test_referral_message(client, auth, db_session, ai):
    jid = job(client, auth, db_session)
    url = f"/api/v1/jobs/{jid}/referral-message"
    r = client.post(url, json={"recipient_name": "Priya Shah", "relation": "alumni"}, headers=auth).json()
    assert r["ai"] is True and r["message"].startswith("Hi Priya") and r["limit"] == "80 words"
    assert "Kubernetes" not in ai["last_input"].split('"skills"')[1].split("]")[0]  # only skills they have

    ai["draft"] = {"message": "Hi, I'm Asha. I have 3 years of Kubernetes experience. Please refer me. Asha"}
    t = client.post(url, json={}, headers=auth).json()
    assert t["ai"] is False and "Kubernetes" not in t["message"] and "Acme" in t["message"]  # invented: template

    ai["draft"] = {"message": "word " * 120}
    assert client.post(url, json={}, headers=auth).json()["ai"] is False  # too long

    ai["draft"] = llm.LLMError("busy", retryable=True)
    note = client.post(url, json={"channel": "linkedin_note", "recipient_name": "Priya"}, headers=auth).json()
    assert note["ai"] is False and len(note["message"]) <= 300 and note["message"].startswith("Hi Priya,")

    ai["draft"] = {"message": "Hi, I'm applying for the Backend Developer role at Acme. Could you refer me? Asha",
                   "subject": "Referral: Backend Developer"}
    mail = client.post(url, json={"channel": "email"}, headers=auth).json()
    assert mail["ai"] and mail["subject"] == "Referral: Backend Developer"
    assert client.post(url, json={"relation": "boss"}, headers=auth).status_code == 422
