"""Step 2: profile save/load, server-side experience level, link safety, missing-info, user isolation."""

FULL = {
    "full_name": "Asha Rao",
    "headline": "CS student",
    "phone": "9999999999",
    "location": "Pune",
    "years_experience": 0.5,
    "links": [{"label": "GitHub", "url": "https://github.com/asha"},
              {"label": "LinkedIn", "url": "https://linkedin.com/in/asha"}],
    "education": [{"degree": "B.Tech CSE", "institution": "COEP", "score": "8.7 CGPA",
                   "start_date": "2022-08-01", "end_date": "2026-05-01"}],
    "experiences": [{"role": "Intern", "company": "Acme", "start_date": "2025-05-01", "end_date": None,
                     "bullets": [{"text": "Built an API"}, {"text": "Cut latency 30%", "priority": 80}]}],
    "projects": [{"name": "Hireloop", "description": "Resume tool",
                  "bullets": [{"text": "React + FastAPI"}],
                  "links": [{"label": "Live demo", "url": "https://hireloop.app"}]}],
    "skills": ["Python", "React.js", "SQL"],
}


def test_profile_starts_empty(client, auth):
    res = client.get("/api/v1/profile", headers=auth)
    assert res.status_code == 200
    body = res.json()
    assert body["email"] == "a@b.com"
    assert body["experiences"] == [] and body["country"] == "IN"


def test_put_then_get_roundtrip(client, auth):
    res = client.put("/api/v1/profile", json=FULL, headers=auth)
    assert res.status_code == 200, res.json()
    body = client.get("/api/v1/profile", headers=auth).json()
    assert body["full_name"] == "Asha Rao"
    assert body["experience_level"] == "fresher"
    assert [b["text"] for b in body["experiences"][0]["bullets"]] == ["Built an API", "Cut latency 30%"]
    assert body["experiences"][0]["bullets"][1]["priority"] == 80
    assert body["projects"][0]["links"] == [{"label": "Live demo", "url": "https://hireloop.app"}]
    assert len(body["links"]) == 2  # project links are not mixed into header links


def test_put_replaces_everything(client, auth):
    client.put("/api/v1/profile", json=FULL, headers=auth)
    smaller = {**FULL, "experiences": [], "projects": [], "years_experience": 4}
    body = client.put("/api/v1/profile", json=smaller, headers=auth).json()
    assert body["experiences"] == [] and body["projects"] == []
    assert body["experience_level"] == "mid"


def test_experience_level_is_not_taken_from_client(client, auth):
    body = client.put("/api/v1/profile", json={**FULL, "experience_level": "senior"}, headers=auth).json()
    assert body["experience_level"] == "fresher"


def test_rejects_unsafe_link(client, auth):
    bad = {**FULL, "links": [{"label": "x", "url": "javascript:alert(1)"}]}
    res = client.put("/api/v1/profile", json=bad, headers=auth)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"


def test_missing_info_for_empty_and_full_profile(client, auth):
    empty = client.get("/api/v1/profile/missing-info", headers=auth).json()
    required = {m["field"] for m in empty if m["required"]}
    assert {"full_name", "phone", "years_experience", "education", "projects"} <= required

    client.put("/api/v1/profile", json=FULL, headers=auth)
    full = client.get("/api/v1/profile/missing-info", headers=auth).json()
    assert not [m for m in full if m["required"]]


def test_users_cannot_see_each_other(client, auth, make_token):
    client.put("/api/v1/profile", json=FULL, headers=auth)
    other = {"Authorization": f"Bearer {make_token(sub='99999999-2222-3333-4444-555555555555', email='b@c.com')}"}
    body = client.get("/api/v1/profile", headers=other).json()
    assert body["full_name"] is None and body["experiences"] == []


def test_profile_requires_login(client):
    assert client.get("/api/v1/profile").status_code == 401


def test_skills_are_normalized_and_deduplicated(client, auth):
    body = client.put("/api/v1/profile", json={**FULL, "skills": ["React.js", "ReactJS", "react", " Python ", "JS"]},
                      headers=auth).json()
    assert body["skills"] == ["JS", "Python", "React.js"]  # first spelling wins, sorted


def test_skills_are_shared_master_list(client, auth, make_token, db_session):
    from app.models import Skill
    client.put("/api/v1/profile", json={"skills": ["Node.js"]}, headers=auth)
    other = {"Authorization": f"Bearer {make_token(sub='99999999-2222-3333-4444-555555555555')}"}
    client.put("/api/v1/profile", json={"skills": ["NodeJS"]}, headers=other)
    db = db_session()
    assert [s.normalized_name for s in db.query(Skill).all()] == ["node"]


def test_confirmed_and_declined_skills_are_respected(client, auth, db_session):
    import uuid
    from app.models import UserSkill
    from app.services.profile import get_or_create_skills
    from tests.conftest import USER_ID

    client.put("/api/v1/profile", json={"skills": ["Python"]}, headers=auth)
    db = db_session()
    docker, kafka = get_or_create_skills(db, ["Docker", "Kafka"])
    uid = uuid.UUID(USER_ID)
    db.add_all([UserSkill(user_id=uid, skill_id=docker.id, source="confirmed", evidence="Hireloop project"),
                UserSkill(user_id=uid, skill_id=kafka.id, source="declined")])
    db.commit()

    body = client.get("/api/v1/profile", headers=auth).json()
    assert body["skills"] == ["Docker", "Python"]  # confirmed shown, declined hidden

    # Saving the form with the same list keeps the confirmed row and its evidence.
    client.put("/api/v1/profile", json={"skills": body["skills"]}, headers=auth)
    db.expire_all()
    row = db.get(UserSkill, (uid, docker.id))
    assert row.source == "confirmed" and row.evidence == "Hireloop project"

    # Adding a previously declined skill yourself turns it into a profile skill.
    client.put("/api/v1/profile", json={"skills": ["Docker", "Python", "Kafka"]}, headers=auth)
    db.expire_all()
    assert db.get(UserSkill, (uid, kafka.id)).source == "resume"


def test_extra_sections_roundtrip(client, auth):
    extra = {
        "certifications": [{"name": "AWS Cloud Practitioner", "issuer": "AWS", "issued_on": "2025-03-01",
                            "url": "https://aws.example/cert"}],
        "achievements": [{"title": "Winner, Smart India Hackathon 2025", "achieved_on": "2025-12-01"}],
        "positions": [{"role": "Tech Lead", "organization": "Coding Club", "start_date": "2024-07-01"}],
        "coursework": ["DBMS", "Operating Systems", "DBMS"],
    }
    body = client.put("/api/v1/profile", json={**FULL, **extra}, headers=auth).json()
    assert body["certifications"][0]["issuer"] == "AWS"
    assert body["achievements"][0]["title"].startswith("Winner")
    assert body["positions"][0]["organization"] == "Coding Club"
    assert body["coursework"] == ["DBMS", "Operating Systems"]

    bad = {**FULL, "certifications": [{"name": "X", "url": "javascript:alert(1)"}]}
    assert client.put("/api/v1/profile", json=bad, headers=auth).status_code == 422
