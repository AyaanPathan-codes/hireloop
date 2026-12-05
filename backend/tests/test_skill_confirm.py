"""Core rule 1: ask before adding a skill. Answers live in user_skills and the question isn't asked again."""
from sqlalchemy import select

from app.models import UserSkill
from app.services import job_queue
from app.workers.tasks import HANDLERS
from tests.test_matching import JD, PROFILE, fake_ai  # noqa: F401  (fixture)

CONFIRM = "/api/v1/skills/confirm"


def _open_job(client, auth, db_session):
    client.put("/api/v1/profile", json=PROFILE, headers=auth)
    jid = client.post("/api/v1/jobs/manual", json={"description": JD}, headers=auth).json()["id"]
    job_queue.run_one(db_session(), HANDLERS)  # extract_job
    client.get(f"/api/v1/jobs/{jid}", headers=auth)
    job_queue.run_one(db_session(), HANDLERS)  # match_job: Docker -> ask
    return jid


def _skills(client, auth, jid):
    job = client.get(f"/api/v1/jobs/{jid}", headers=auth).json()
    return {s["name"]: (s["status"], s["evidence"]) for s in job["skills"]}, job["fit"]


def test_yes_needs_where(client, auth):
    for body in ({"skill": "Docker", "decision": "confirmed"},
                 {"skill": "Docker", "decision": "confirmed", "evidence": "   "},
                 {"skill": " ", "decision": "declined"},
                 {"skill": "Docker", "decision": "maybe"}):
        r = client.post(CONFIRM, json=body, headers=auth)
        assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_needs_login(client):
    assert client.post(CONFIRM, json={"skill": "Docker", "decision": "declined"}).status_code == 401


def test_confirm_turns_ask_into_have_without_new_ai_call(client, auth, db_session, fake_ai):
    jid = _open_job(client, auth, db_session)
    assert _skills(client, auth, jid)[0]["Docker"][0] == "ask"
    calls = len(fake_ai["calls"])

    r = client.post(CONFIRM, json={"skill": "Docker", "decision": "confirmed",
                                   "evidence": "Project: Hireloop (containerised the API)"}, headers=auth)
    assert r.status_code == 200 and r.json()["source"] == "confirmed"

    got, f = _skills(client, auth, jid)
    assert got["Docker"] == ("have", "You confirmed: Project: Hireloop (containerised the API)")
    assert f["ask"] == [] and f["missing"] == []
    assert not job_queue.run_one(db_session(), HANDLERS) and len(fake_ai["calls"]) == calls  # cache kept

    # confirmed skills show on the profile, and saving the profile keeps the evidence
    prof = client.get("/api/v1/profile", headers=auth).json()
    assert "Docker" in prof["skills"]
    client.put("/api/v1/profile", json={**PROFILE, "skills": prof["skills"]}, headers=auth)
    s = db_session()
    us = s.scalars(select(UserSkill).where(UserSkill.source == "confirmed")).one()
    assert us.evidence == "Project: Hireloop (containerised the API)"


def test_decline_is_remembered_and_not_asked_again(client, auth, db_session, fake_ai):
    jid = _open_job(client, auth, db_session)
    client.post(CONFIRM, json={"skill": "docker", "decision": "declined", "evidence": "ignored"}, headers=auth)

    got, f = _skills(client, auth, jid)
    assert got["Docker"] == ("gap", "You said you haven't used it")
    assert f["ask"] == [] and "Docker" in f["missing"]
    assert "Docker" not in client.get("/api/v1/profile", headers=auth).json()["skills"]

    # a profile change redoes the AI check, but Docker isn't sent to it again
    client.put("/api/v1/profile", json={**PROFILE, "skills": ["PostgreSQL", "Kafka"]}, headers=auth)
    calls = len(fake_ai["calls"])
    client.get(f"/api/v1/jobs/{jid}", headers=auth)
    job_queue.run_one(db_session(), HANDLERS)
    assert len(fake_ai["calls"]) == calls  # nothing left to ask
    assert _skills(client, auth, jid)[0]["Docker"][0] == "gap"

    # declined rows survive profile saves; adding the skill yourself makes it a profile skill
    s = db_session()
    assert s.scalars(select(UserSkill).where(UserSkill.source == "declined")).one()
    client.put("/api/v1/profile", json={**PROFILE, "skills": ["PostgreSQL", "Docker"]}, headers=auth)
    assert _skills(client, auth, jid)[0]["Docker"] == ("have", "In your skills")


def test_answer_never_downgrades_a_resume_skill(client, auth, db_session):
    client.put("/api/v1/profile", json={**PROFILE, "skills": ["PostgreSQL", "Docker"]}, headers=auth)
    r = client.post(CONFIRM, json={"skill": "Docker", "decision": "declined"}, headers=auth)
    assert r.json()["source"] == "resume"
    assert "Docker" in client.get("/api/v1/profile", headers=auth).json()["skills"]


def test_change_of_mind(client, auth):
    client.post(CONFIRM, json={"skill": "Docker", "decision": "declined"}, headers=auth)
    r = client.post(CONFIRM, json={"skill": "Docker", "decision": "confirmed", "evidence": "Internship at Acme"},
                    headers=auth)
    assert {k: r.json()[k] for k in ("skill", "source", "evidence")} == {"skill": "Docker", "source": "confirmed", "evidence": "Internship at Acme"}
    r = client.post(CONFIRM, json={"skill": "Docker", "decision": "declined"}, headers=auth)
    assert {k: r.json()[k] for k in ("skill", "source", "evidence")} == {"skill": "Docker", "source": "declined", "evidence": None}


def test_list_change_and_undo_answers(client, auth, make_token):
    client.put("/api/v1/profile", json={**PROFILE, "skills": ["PostgreSQL"]}, headers=auth)
    client.post(CONFIRM, json={"skill": "Jest", "decision": "confirmed", "evidence": "Project: Hireloop"}, headers=auth)
    client.post(CONFIRM, json={"skill": "GCP", "decision": "declined"}, headers=auth)
    answers = client.get("/api/v1/skills/answers", headers=auth).json()
    assert [(a["skill"], a["source"]) for a in answers] == [("Jest", "confirmed"), ("GCP", "declined")]

    # someone else can't see or delete them
    other = {"Authorization": f"Bearer {make_token(sub='99999999-2222-3333-4444-555555555555')}"}
    assert client.get("/api/v1/skills/answers", headers=other).json() == []
    jest = answers[0]["skill_id"]
    assert client.delete(f"/api/v1/skills/answers/{jest}", headers=other).status_code == 404

    # change: yes -> no
    client.post(CONFIRM, json={"skill": "Jest", "decision": "declined"}, headers=auth)
    assert "Jest" not in client.get("/api/v1/profile", headers=auth).json()["skills"]

    # undo: the question can be asked again; profile skills can't be removed this way
    assert client.delete(f"/api/v1/skills/answers/{jest}", headers=auth).status_code == 204
    assert [a["skill"] for a in client.get("/api/v1/skills/answers", headers=auth).json()] == ["GCP"]
    assert client.delete(f"/api/v1/skills/answers/{jest}", headers=auth).status_code == 404
    pg = client.post(CONFIRM, json={"skill": "PostgreSQL", "decision": "declined"}, headers=auth).json()
    assert client.delete(f"/api/v1/skills/answers/{pg['skill_id']}", headers=auth).status_code == 404
    assert "PostgreSQL" in client.get("/api/v1/profile", headers=auth).json()["skills"]
