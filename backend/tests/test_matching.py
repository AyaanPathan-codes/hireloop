"""Skill matching: aliases, coursework, project text, implied skills, then the AI for leftovers (cached)."""
import pytest

from app.schemas.job import ExtractedJob, SkillMatchResult
from app.services import job_queue, llm, matching
from app.services.skills import normalize
from app.workers.tasks import HANDLERS

JD = "Backend Developer at Acme, Pune. 0-1 years of experience. OOP, DSA, REST APIs, Flask, SQL, AWS and Docker."
JOB = {"title": "Backend Developer", "company": "Acme", "skills": [
    {"name": n, "importance": "required"} for n in
    ("Object Oriented Programming", "Data Structures and Algorithms", "REST APIs", "Flask", "SQL", "AWS", "Docker")]}
PROFILE = {
    "years_experience": 0,
    "skills": ["PostgreSQL"],
    "coursework": ["OOPs", "Data Structures & Algorithms"],
    "projects": [{"name": "Hireloop", "description": "Job matching app",
                  "bullets": [{"text": "Built REST APIs with Flask and deployed them on AWS EC2"}], "links": []}],
}


@pytest.fixture
def fake_ai(monkeypatch):
    state = {"match": {"results": [
        {"skill": "Docker", "status": "ask", "evidence": "Project: Hireloop (deployed on EC2)"},
        {"skill": "Kafka", "status": "have", "evidence": "made up"},  # not asked: ignored
    ]}, "calls": []}

    def generate(name, schema, text):
        state["calls"].append(name)
        return schema.model_validate(JOB if schema is ExtractedJob else state["match"])
    monkeypatch.setattr(llm, "generate", generate)
    return state


@pytest.mark.parametrize("a,b", [("OOPs", "Object Oriented Programming"), ("DSA", "Data Structures & Algorithms"),
                                 ("Object Oriented Programming (OOP)", "OOP"), ("REST APIs", "RESTful API"),
                                 ("OS", "Operating Systems"), ("DBMS", "Database Management Systems")])
def test_aliases(a, b):
    assert matching.key(a) == matching.key(b)


def test_rules_use_coursework_projects_and_implied_skills(client, auth, db_session, fake_ai):
    client.put("/api/v1/profile", json=PROFILE, headers=auth)
    jid = client.post("/api/v1/jobs/manual", json={"description": JD}, headers=auth).json()["id"]
    job_queue.run_one(db_session(), HANDLERS)  # extract_job

    job = client.get(f"/api/v1/jobs/{jid}", headers=auth).json()
    got = {s["name"]: (s["status"], s["evidence"]) for s in job["skills"]}
    assert got["Object Oriented Programming"] == ("have", "Coursework: OOPs")
    assert got["Data Structures and Algorithms"] == ("have", "Coursework: Data Structures & Algorithms")
    assert got["REST APIs"] == ("have", "Project: Hireloop")
    assert got["Flask"] == ("have", "Project: Hireloop")
    assert got["AWS"] == ("have", "Project: Hireloop")
    assert got["SQL"] == ("have", "In your skills")  # PostgreSQL implies SQL
    assert got["Docker"] == ("checking", None)
    assert job["fit"]["matching"] == "checking"

    job_queue.run_one(db_session(), HANDLERS)  # match_job: only Docker goes to the AI
    job = client.get(f"/api/v1/jobs/{jid}", headers=auth).json()
    got = {s["name"]: (s["status"], s["evidence"]) for s in job["skills"]}
    assert got["Docker"] == ("ask", "Project: Hireloop (deployed on EC2)")
    assert job["fit"]["matching"] == "ai" and job["fit"]["ask"] == ["Docker"]
    assert job["fit"]["reasons"][-1] == "You have 6 of 7 required skills; 1 more to confirm."
    assert job["fit"]["label"] == "Good fit"

    # cached: opening the job again doesn't call the AI
    calls = len(fake_ai["calls"])
    client.get(f"/api/v1/jobs/{jid}", headers=auth)
    assert not job_queue.run_one(db_session(), HANDLERS) and len(fake_ai["calls"]) == calls


def test_profile_change_redoes_the_ai_check(client, auth, db_session, fake_ai):
    client.put("/api/v1/profile", json=PROFILE, headers=auth)
    jid = client.post("/api/v1/jobs/manual", json={"description": JD}, headers=auth).json()["id"]
    job_queue.run_one(db_session(), HANDLERS)
    client.get(f"/api/v1/jobs/{jid}", headers=auth)
    job_queue.run_one(db_session(), HANDLERS)

    client.put("/api/v1/profile", json={**PROFILE, "skills": ["PostgreSQL", "Docker"]}, headers=auth)
    job = client.get(f"/api/v1/jobs/{jid}", headers=auth).json()
    assert {s["name"]: s["status"] for s in job["skills"]}["Docker"] == "have"  # rules now place it
    assert job["fit"]["matching"] == "rules" and job["fit"]["missing"] == []


def test_job_list_never_starts_the_ai(client, auth, db_session, fake_ai):
    client.put("/api/v1/profile", json=PROFILE, headers=auth)
    client.post("/api/v1/jobs/manual", json={"description": JD}, headers=auth)
    job_queue.run_one(db_session(), HANDLERS)
    item = client.get("/api/v1/jobs", headers=auth).json()["items"][0]
    assert item["fit"]["matching"] == "rules" and "Docker" in item["fit"]["missing"]
    assert not job_queue.run_one(db_session(), HANDLERS)


def test_ai_failure_falls_back_to_rules(client, auth, db_session, fake_ai, monkeypatch):
    client.put("/api/v1/profile", json=PROFILE, headers=auth)
    jid = client.post("/api/v1/jobs/manual", json={"description": JD}, headers=auth).json()["id"]
    job_queue.run_one(db_session(), HANDLERS)
    client.get(f"/api/v1/jobs/{jid}", headers=auth)

    def boom(*a, **k):
        raise llm.LLMError("bad output")
    monkeypatch.setattr(llm, "generate", boom)
    job_queue.run_one(db_session(), HANDLERS)
    job = client.get(f"/api/v1/jobs/{jid}", headers=auth).json()
    assert job["fit"]["matching"] == "ai_failed" and "Docker" in job["fit"]["missing"]


def test_short_words_in_text_are_not_matched():
    from app.schemas.profile import ProfileOut
    p = ProfileOut.model_validate({"projects": [{"name": "Store", "bullets": [{"text": "Helped the team go live in R&D"}]}]})
    m = matching.build_profile(p)
    assert m.find("Go") is None and m.find("R") is None


def test_normalize_keeps_old_behaviour():
    assert normalize("React.js") == normalize("ReactJS") == "react"
    assert normalize("JS") == "javascript"
