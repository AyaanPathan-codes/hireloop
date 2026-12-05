"""Tailoring (build step 6): quota (core rule 6), no invented facts (core rule 2), page fit and cuts,
rebuilds, private downloads with expiring links (core rule 12)."""
import shutil
import subprocess
from datetime import datetime, timedelta, timezone

import pytest

from app.models import TailoredResume
from app.schemas.job import ExtractedJob, SkillMatchResult
from app.services import job_queue, llm, storage, tailoring
from app.services.resume_engine import engine
from app.workers.tasks import HANDLERS

JD = "Backend Developer at Acme, Pune. 0-1 years. Java, Spring Boot, PostgreSQL, Docker, Kubernetes. " * 2
JOB = {"title": "Backend Developer", "company": "Acme", "skills": [
    {"name": n, "importance": "required"} for n in ("Java", "Spring Boot", "PostgreSQL", "Docker", "Kubernetes")]}
PROFILE = {
    "full_name": "Asha Rao", "phone": "+91 90000 00000", "location": "Pune", "years_experience": 0,
    "summary": "Backend developer who built 3 Spring Boot services.",
    "skills": ["Java", "Spring Boot", "PostgreSQL", "Docker"],
    "education": [{"degree": "B.Tech CSE", "institution": "VU Pune", "score": "CGPA: 8.6/10",
                   "end_date": "2026-06-01"}],
    "experiences": [{"role": "SDE Intern", "company": "AB Infotech", "start_date": "2026-01-01",
                     "end_date": "2026-07-01", "bullets": [
                         {"text": "Built 15 REST APIs with Spring Boot and PostgreSQL"},
                         {"text": "Wrote unit tests with JUnit"},
                         {"text": "Fixed bugs reported by the QA team"}]}],
    "projects": [{"name": "URL Shortener", "description": "Java, Spring Boot, Redis", "links": [], "bullets": [
        {"text": "Cut redirect latency from 120 ms to 35 ms with Redis caching"},
        {"text": "Packaged the service with Docker"},
        {"text": "Added rate limiting per user"}]}],
}
PARSED = {  # an uploaded resume, as the parse_resume AI returns it
    "full_name": "Asha R.", "summary": "Data person.", "skills": ["Python", "Pandas", "SQL"],
    "education": [{"degree": "B.Tech CSE", "institution": "VU Pune", "end_date": "2026-06"}],
    "experiences": [{"role": "Data Intern", "company": "Beta", "start_date": "2025-01", "end_date": "2025-06",
                     "bullets": ["Cleaned 2 million rows with Pandas", "Built SQL reports for sales"]}],
}
AI = {
    "summary": "Backend developer who built 3 Spring Boot services, now targeting Java backend roles.",
    "bullets": [
        {"id": "e0.0", "priority": 95, "text": "Developed **15 REST APIs** in Spring Boot backed by PostgreSQL"},  # ok
        {"id": "e0.1", "priority": 40, "text": "Wrote 200 unit tests with JUnit"},  # adds a number: rejected
        {"id": "e0.2", "priority": 10, "text": "Fixed bugs"},
        {"id": "p0.0", "priority": 90, "text": "Cut redirect latency from 120 ms to 35 ms with Redis caching"},
        {"id": "p0.1", "priority": 80, "text": "Packaged and deployed the service with Docker and Kubernetes"},  # rejected
        {"id": "p0.2", "priority": 20, "text": "Added per-user rate limiting"},
    ],
    "skill_groups": [{"label": "Languages", "items": ["Java", "Kubernetes"]},  # Kubernetes isn't theirs: dropped
                     {"label": "Frameworks", "items": ["Spring Boot"]}],
}


@pytest.fixture
def fake(monkeypatch, tmp_path):
    """Fake AI and a fake LaTeX compile: the PDF is the .tex text; pages from a counter we control."""
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "local_storage_dir", str(tmp_path))
    monkeypatch.setattr(get_settings(), "free_tailors_per_month", 3)  # not the local .env value
    state = {"ai": AI, "pages": lambda tex: 1, "calls": [], "parsed": PARSED}

    def generate(name, schema, text):
        state["calls"].append(name)
        if schema is ExtractedJob:
            return schema.model_validate(JOB)
        if schema is SkillMatchResult:
            return schema.model_validate({"results": []})
        if schema.__name__ == "ParsedResume":
            return schema.model_validate(state["parsed"])
        if isinstance(state["ai"], Exception):
            raise state["ai"]
        return schema.model_validate(state["ai"])
    monkeypatch.setattr(llm, "generate", generate)
    monkeypatch.setattr(engine, "compile_pdf", lambda tex: tex.encode("utf-8"))
    monkeypatch.setattr(engine, "count_pages", lambda pdf: state["pages"](pdf.decode("utf-8")))
    monkeypatch.setattr(engine, "_last_page_chars", lambda pdf: 5000)
    return state


def run_all(db_session):
    while job_queue.run_one(db_session(), HANDLERS):
        pass


def setup_job(client, auth, db_session, profile=PROFILE):
    client.put("/api/v1/profile", json=profile, headers=auth)
    jid = client.post("/api/v1/jobs/manual", json={"description": JD}, headers=auth).json()["id"]
    run_all(db_session)
    return jid


def tailor(client, auth, jid, **extra):
    return client.post("/api/v1/tailor", json={"job_id": jid, **extra}, headers=auth)


def test_safe_rewrite_keeps_facts():
    foreign = {"kubernete"}
    assert tailoring.safe_rewrite("Built 15 APIs", "Built **15** REST APIs", foreign) == "Built **15** REST APIs"
    assert tailoring.safe_rewrite("Built 15 APIs", "Built 20 APIs", foreign) == "Built 15 APIs"  # changed number
    assert tailoring.safe_rewrite("Used Docker", "Used Docker and Kubernetes", foreign) == "Used Docker"
    assert tailoring.safe_rewrite("Used Docker", "Used **Docker", foreign) == "Used Docker"  # broken bold
    assert tailoring.safe_rewrite("Used Docker", "", foreign) == "Used Docker"


def test_tailor_builds_with_safe_rewrites(client, auth, db_session, fake):
    jid = setup_job(client, auth, db_session)
    r = tailor(client, auth, jid)
    assert r.status_code == 201 and r.json()["status"] == "building"
    run_all(db_session)

    t = client.get(f"/api/v1/tailor/{r.json()['id']}", headers=auth).json()
    assert t["status"] == "ready" and t["tailored"] and t["pages"] == 1 and t["cut"] == []
    tex = storage.read(db_session().get(TailoredResume, __import__("uuid").UUID(t["id"])).tex_path).decode()
    assert r"\textbf{15 REST APIs}" in tex  # good rewrite used
    assert "200 unit tests" not in tex and "Wrote unit tests with JUnit" in tex  # invented number rejected
    assert "Kubernetes" not in tex  # job skill the user doesn't have: never on the resume
    assert "now targeting Java backend roles" in tex
    assert tex.index("Education") < tex.index("Experience")  # fresher: education first (India default)

    link = client.get(f"/api/v1/tailor/{t['id']}/download", params={"format": "tex"}, headers=auth).json()["url"]
    path = link.split("/api/v1", 1)[1]
    got = client.get("/api/v1" + path)
    assert got.status_code == 200 and "attachment" in got.headers["content-disposition"]
    assert got.headers["content-disposition"].endswith('Asha_Rao_Acme_Resume.tex"')


def test_free_quota_is_three_a_month(client, auth, db_session, fake):
    jid = setup_job(client, auth, db_session)
    for _ in range(3):
        assert tailor(client, auth, jid).status_code == 201
    r = tailor(client, auth, jid)
    assert r.status_code == 402 and r.json()["error"]["code"] == "QUOTA_EXCEEDED"
    assert client.get("/api/v1/tailor/quota", headers=auth).json() == {"used": 3, "limit": 3, "left": 0}

    # failed builds give the use back; last month's don't count
    s = db_session()
    rows = s.query(TailoredResume).all()
    rows[0].status = "failed"
    rows[1].created_at = datetime.now(timezone.utc) - timedelta(days=40)
    s.commit()
    assert client.get("/api/v1/tailor/quota", headers=auth).json()["left"] == 2


def test_incomplete_profile_blocks_without_using_quota(client, auth, db_session, fake):
    jid = setup_job(client, auth, db_session, {**PROFILE, "phone": None})
    r = tailor(client, auth, jid)
    assert r.status_code == 422 and r.json()["error"]["code"] == "PROFILE_INCOMPLETE"
    assert any(m["field"] == "header.phone" for m in r.json()["error"]["details"]["missing"])
    assert client.get("/api/v1/tailor/quota", headers=auth).json()["used"] == 0


def test_resumes_are_private(client, auth, make_token, db_session, fake):
    jid = setup_job(client, auth, db_session)
    tid = tailor(client, auth, jid).json()["id"]
    run_all(db_session)
    other = {"Authorization": f"Bearer {make_token(sub='99999999-2222-3333-4444-555555555555')}"}
    assert client.get(f"/api/v1/tailor/{tid}", headers=other).status_code == 404
    assert client.get(f"/api/v1/tailor/{tid}/download", headers=other).status_code == 404
    assert client.post(f"/api/v1/tailor/{tid}/rebuild", json={}, headers=other).status_code == 404
    assert client.get("/api/v1/tailor", headers=other).json() == []
    assert tailor(client, other, jid).status_code == 404  # someone else's pasted job


def test_bad_or_expired_links(client, auth, db_session, fake, monkeypatch):
    jid = setup_job(client, auth, db_session)
    tid = tailor(client, auth, jid).json()["id"]
    run_all(db_session)
    url = client.get(f"/api/v1/tailor/{tid}/download", headers=auth).json()["url"]
    token = url.rsplit("/", 1)[1]
    assert client.get(f"/api/v1/files/{token[:-2]}xx").status_code == 404  # forged
    monkeypatch.setattr(storage.time, "time", lambda: datetime.now().timestamp() + storage.LINK_SECONDS + 5)
    assert client.get(f"/api/v1/files/{token}").status_code == 404  # expired


def test_cuts_lowest_priority_and_put_back(client, auth, db_session, fake):
    # "too long" while the resume still has the 'Fixed bugs' bullet (AI priority 10)
    fake["pages"] = lambda tex: 2 if "Fixed bugs" in tex else 1
    jid = setup_job(client, auth, db_session)
    tid = tailor(client, auth, jid).json()["id"]
    run_all(db_session)
    t = client.get(f"/api/v1/tailor/{tid}", headers=auth).json()
    assert [(c["entry"], c["original"]) for c in t["cut"]] == [("SDE Intern", "Fixed bugs reported by the QA team")]

    # put it back as a 2-page resume: free within 24 hours, the bullet is pinned and something else goes
    fake["pages"] = lambda tex: 1
    r = client.post(f"/api/v1/tailor/{tid}/rebuild",
                    json={"pages": 2, "restore": ["Fixed bugs reported by the QA team", "not a cut bullet"]},
                    headers=auth)
    assert r.status_code == 200 and r.json()["id"] == tid and r.json()["pinned"] == ["Fixed bugs reported by the QA team"]
    run_all(db_session)
    t = client.get(f"/api/v1/tailor/{tid}", headers=auth).json()
    assert t["status"] == "ready" and t["cut"] == [] and t["pages_requested"] == 2
    assert client.get("/api/v1/tailor/quota", headers=auth).json()["used"] == 1


def test_rebuild_after_24_hours_starts_a_new_one(client, auth, db_session, fake):
    jid = setup_job(client, auth, db_session)
    tid = tailor(client, auth, jid).json()["id"]
    run_all(db_session)
    s = db_session()
    s.query(TailoredResume).one().created_at = datetime.now(timezone.utc) - timedelta(hours=25)
    s.commit()
    r = client.post(f"/api/v1/tailor/{tid}/rebuild", json={}, headers=auth)
    assert r.json()["id"] != tid
    assert client.get("/api/v1/tailor/quota", headers=auth).json()["used"] == 2


def test_ai_down_builds_from_profile_as_is(client, auth, db_session, fake):
    fake["ai"] = llm.LLMError("bad output")  # not retryable
    jid = setup_job(client, auth, db_session)
    tid = tailor(client, auth, jid).json()["id"]
    run_all(db_session)
    t = client.get(f"/api/v1/tailor/{tid}", headers=auth).json()
    assert t["status"] == "ready" and t["tailored"] is False and t["rewritten"] == 0


def test_latex_failure_is_reported_and_refunded(client, auth, db_session, fake, monkeypatch):
    def broken(tex):
        raise engine.CompileError("! Undefined control sequence.")
    monkeypatch.setattr(engine, "compile_pdf", broken)
    jid = setup_job(client, auth, db_session)
    tid = tailor(client, auth, jid).json()["id"]
    run_all(db_session)
    t = client.get(f"/api/v1/tailor/{tid}", headers=auth).json()
    assert t["status"] == "failed" and "couldn't build" in t["error"]
    assert client.get("/api/v1/tailor/quota", headers=auth).json()["used"] == 0


def test_job_must_be_read_first(client, auth, db_session, fake):
    client.put("/api/v1/profile", json=PROFILE, headers=auth)
    jid = client.post("/api/v1/jobs/manual", json={"description": JD}, headers=auth).json()["id"]
    r = tailor(client, auth, jid)  # extract_job not run yet
    assert r.status_code == 409 and r.json()["error"]["code"] == "JOB_NOT_READY"


def test_engine_reports_latex_that_never_started(monkeypatch):
    """Engine bug fix: no log file (LaTeX didn't start) used to crash with FileNotFoundError."""
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 1, b"", b"cannot start"))
    with pytest.raises(engine.CompileError, match="cannot start"):
        engine.compile_pdf(r"\documentclass{article}\begin{document}x\end{document}")


@pytest.mark.skipif(not shutil.which("pdflatex"), reason="pdflatex not installed")
def test_real_latex_escapes_user_text():
    """Core rule 11: special characters in user text compile as text, not LaTeX commands."""
    from app.schemas.profile import ProfileOut
    p = ProfileOut.model_validate({**PROFILE, "email": "a@b.com", "summary": r"100% sure \input{/etc/passwd} & $5 #1_x"})
    prof, _ = tailoring.engine_profile(p, None, set(), p.skills, set())
    r = engine.build_resume(prof, 1)
    assert r.pages == 1 and r.pdf.startswith(b"%PDF")
    assert r"\textbackslash{}input" in r.tex and r"100\% sure" in r.tex


def test_engine_turns_unprintable_unicode_into_plain_text():
    """Engine bug fix: AI and pasted text contain characters pdflatex has no glyph for (U+202F in "30 ms",
    U+2011 in "per-user"); the build used to fail with "Unicode character not set up for use with LaTeX"."""
    out = engine.tex("30\u202fms per\u2011user \u20b910 caf\u00e9 \u2192 done \U0001F680 \u201cok\u201d")
    assert out == "30 ms per-user Rs. 10 caf\u00e9 -\\textgreater{} done  \"ok\""
    assert engine.tex("2020\u20132024") == "2020--2024"  # en dash still a range


@pytest.mark.skipif(not shutil.which("pdflatex"), reason="pdflatex not installed")
def test_real_latex_with_unicode_from_ai():
    from app.schemas.profile import ProfileOut
    p = ProfileOut.model_validate({**PROFILE, "email": "a@b.com",
                                   "summary": "Cut response time to 30\u202fms with per\u2011user limits \u2192 \u20b95 \U0001F680"})
    prof, _ = tailoring.engine_profile(p, None, set(), p.skills, set())
    assert engine.build_resume(prof, 1).pdf.startswith(b"%PDF")


def test_one_name_per_skill_in_the_jobs_spelling():
    names, _ = tailoring.display_skills(["Java", "Java 17+", "REST APIs", "PostgreSQL", "C++"],
                                        ["Java 17+", "RESTful API", "Postgres"])
    assert names == ["Java 17+", "RESTful API", "Postgres", "C++"]
    assert tailoring.display_skills(["Java", "Java 17+"], ["Java"])[0] == ["Java"]
    assert tailoring.display_skills(["Java 17+", "Java"], [])[0] == ["Java"]  # no job: the plain name


def test_ats_score_with_and_without_a_job():
    from app.services import ats
    text = "\n".join(["Asha Rao a@b.com +91 90000 00000 linkedin.com/in/asha", "Education", "B.Tech", "Skills",
                      "Java, Postgres", "Experience"] + ["Built 15 REST APIs with Spring Boot for 2000 users"] * 30)
    job = ats.JobTerms(required=["Java", "PostgreSQL", "Kubernetes"], nice=["Spring Boot"])
    r = ats.score(text, job)
    assert r.matched == ["Java", "PostgreSQL", "Spring Boot"] and r.missing == ["Kubernetes"]
    assert r.reworded == ["PostgreSQL"]  # found as "Postgres": the job's spelling is better for ATS
    by = {c.name: c for c in r.checks}
    assert by["Job keywords"].points == round(35 * 5 / 7) and not by["Job's wording"].ok
    assert by["Contact details"].ok and by["Standard sections"].ok and by["Measurable impact"].ok
    assert sum(c.out_of for c in r.checks) == 100 and all(c.why for c in r.checks)
    plain = ats.score(text)
    assert [c.name for c in plain.checks] == ["Standard sections", "Contact details", "Measurable impact",
                                              "Action verbs", "Bullet length", "Clear language", "Length"]
    assert sum(c.out_of for c in plain.checks) == 100
    verbs = next(c for c in plain.checks if c.name == "Action verbs")
    assert not verbs.ok and '"Built" opens 30 bullets' in verbs.fix  # the same verb every time loses points
    assert plain.score < 100
    assert ats.score("Go developer at Google").matched == []
    assert ats.score("Built tools in Go", ats.JobTerms(["Go"])).matched == ["Go"]
    assert ats.score("Worked at Google", ats.JobTerms(["Go"])).missing == ["Go"]


def test_ats_score_explains_what_to_fix():
    from app.services import ats
    text = "\n".join([
        "Asha Rao", "a@b.com", "Education", "B.Tech CSE", "Skills", "Python, SQL", "Projects",
        "\u2022 Responsible for the backend of a college fest website that was used by",
        "students and staff during the fest",
        "\u2022 Worked on a chatbot",
        "\u2022 Built a REST API in Flask serving 1200 requests a day for the placement cell",
        "\u2022 I am a hardworking team player",
    ])
    bullets = ats.bullets_of(text)
    assert len(bullets) == 4 and bullets[0].endswith("students and staff during the fest")  # wrapped line joined
    by = {c.name: c for c in ats.score(text).checks}
    assert not by["Action verbs"].ok and by["Action verbs"].examples[0].startswith("Responsible for")
    assert not by["Measurable impact"].ok and by["Measurable impact"].examples
    assert not by["Clear language"].ok and '"hardworking"' in by["Clear language"].detail
    assert not by["Contact details"].ok and "phone" in by["Contact details"].detail
    assert "Worked on a chatbot (4 words)" in by["Bullet length"].examples
    d = ats.to_dict(ats.score(text))
    assert all(c["lost"] == c["out_of"] - c["points"] for c in d["checks"])


def test_job_page_and_tailored_resume_show_ats(client, auth, db_session, fake):
    jid = setup_job(client, auth, db_session)
    job = client.get(f"/api/v1/jobs/{jid}", headers=auth).json()
    assert job["ats"]["missing"] == ["Kubernetes"] and 0 < job["ats"]["score"] < 100
    tid = tailor(client, auth, jid).json()["id"]
    run_all(db_session)
    t = client.get(f"/api/v1/tailor/{tid}", headers=auth).json()
    assert t["ats_before"]["score"] == job["ats"]["score"]
    assert t["ats_after"]["score"] >= t["ats_before"]["score"] and t["match_score"] is not None


def test_tailor_from_upload_keeps_profile(client, auth, db_session, fake):
    import io
    import docx
    d = docx.Document()
    d.add_paragraph("Asha R. Data Intern at Beta. Cleaned 2 million rows with Pandas. " * 5)
    buf = io.BytesIO()
    d.save(buf)
    jid = setup_job(client, auth, db_session)
    client.post("/api/v1/skills/confirm", json={"skill": "Kubernetes", "decision": "confirmed", "evidence": "Project"},
                headers=auth)
    before = client.get("/api/v1/profile", headers=auth).json()
    r = client.post("/api/v1/tailor/upload", data={"job_id": jid, "pages": "1"},
                    files={"file": ("cv.docx", buf.getvalue(), "application/octet-stream")}, headers=auth)
    assert r.status_code == 201 and r.json()["source"] == "upload" and r.json()["source_name"] == "cv.docx"
    run_all(db_session)
    t = client.get(f"/api/v1/tailor/{r.json()['id']}", headers=auth).json()
    assert t["status"] == "ready", t["error"]
    tr = db_session().get(TailoredResume, __import__("uuid").UUID(t["id"]))
    tex = storage.read(tr.tex_path).decode()
    assert "Data Intern" in tex and "SDE Intern" not in tex  # the upload, not the profile
    assert "Pandas" in tex and "Kubernetes" in tex and "Spring Boot" not in tex  # its skills + confirmed, not profile
    assert "+91 90000 00000" in tex  # phone missing on the upload: taken from the profile
    assert client.get("/api/v1/profile", headers=auth).json() == before  # profile unchanged
    calls = fake["calls"].count("x") + len([c for c in fake["calls"] if c == "parse_resume"])
    client.post(f"/api/v1/tailor/{t['id']}/rebuild", json={"pages": 2}, headers=auth)
    run_all(db_session)
    assert len([c for c in fake["calls"] if c == "parse_resume"]) == calls  # read once, not again on rebuild

    bad = client.post("/api/v1/tailor/upload", data={"job_id": jid}, files={"file": ("a.txt", b"hello", "text/plain")},
                      headers=auth)
    assert bad.status_code == 400


def test_standalone_ats_check(client, auth, fake):
    text = "\n".join(["Asha a@b.com +91 90000 00000 GitHub", "Skills: Java, Spring Boot", "Experience",
                      "Education"] + ["Built 3 APIs in Java"] * 40)
    r = client.post("/api/v1/ats/check", data={"text": text}, headers=auth).json()
    assert r["with_job"] is False and r["score"] > 0
    r = client.post("/api/v1/ats/check", data={"text": text, "job_description": JD}, headers=auth).json()
    assert r["with_job"] and r["job_title"] == "Backend Developer" and "Kubernetes" in r["missing"]
    assert client.post("/api/v1/ats/check", data={"text": "short"}, headers=auth).status_code == 422
    assert client.post("/api/v1/ats/check", data={"text": text}).status_code == 401


def test_job_spelling_and_implied_skills():
    own = ["Micro Services Architecture", "JWT Authentication", "Hibernate", "Redis", "Spring Boot", "React Native"]
    job = ["Microservices", "JWT", "JPA/Hibernate", "NoSQL", "Spring", "Spring Cloud", "React"]
    names, lookup = tailoring.display_skills(own, job)
    assert names == ["Microservices", "JWT", "JPA/Hibernate", "Redis", "Spring Boot", "React Native"]
    added = tailoring.implied_job_skills(own, job, lookup)
    assert added == [("NoSQL", "Redis"), ("Spring", "Spring Boot")]  # never Spring Cloud or React


def test_changes_recorded_and_tailor_from_earlier_source(client, auth, db_session, fake):
    import io
    import docx
    jid = setup_job(client, auth, db_session)
    tid = tailor(client, auth, jid).json()["id"]
    run_all(db_session)
    ch = client.get(f"/api/v1/tailor/{tid}", headers=auth).json()["changes"]
    assert set(ch) >= {"renamed", "added", "rewrites", "summary"}

    d = docx.Document()
    d.add_paragraph("Asha R. Data Intern at Beta. Cleaned 2 million rows with Pandas. " * 5)
    buf = io.BytesIO()
    d.save(buf)
    up = client.post("/api/v1/tailor/upload", data={"job_id": jid}, headers=auth,
                     files={"file": ("mine.docx", buf.getvalue(), "application/octet-stream")}).json()
    run_all(db_session)
    src = client.get("/api/v1/tailor/sources", headers=auth).json()
    assert [s["name"] for s in src] == ["mine.docx"] and src[0]["id"] == f"upload:{up['id']}"
    parses = fake["calls"].count("parse_resume")
    again = client.post("/api/v1/tailor", json={"job_id": jid, "source": src[0]["id"]}, headers=auth).json()
    run_all(db_session)
    t = client.get(f"/api/v1/tailor/{again['id']}", headers=auth).json()
    assert t["status"] == "ready" and t["source_name"] == "mine.docx"
    assert fake["calls"].count("parse_resume") == parses  # already read: no AI call
    bad = client.post("/api/v1/tailor", json={"job_id": jid, "source": f"upload:{tid}"}, headers=auth)
    assert bad.status_code == 404  # a profile resume isn't a file source


def test_recommended_pages():
    from types import SimpleNamespace as J
    rec = tailoring.recommended_pages
    assert rec(J(experience_label="senior", experience_min_years=5), 0)[0] == 2
    assert rec(J(experience_label="mid", experience_min_years=None), 0)[0] == 2
    assert rec(J(experience_label="unknown", experience_min_years=3), 0)[0] == 2
    assert rec(J(experience_label="fresher", experience_min_years=0), 2.5)[0] == 2  # 2+ years yourself
    assert rec(J(experience_label="fresher", experience_min_years=0), 0.5) [0] == 1
    assert rec(J(experience_label="junior", experience_min_years=1), None)[0] == 1


def test_quick_ats_resume_from_pasted_jd(client, auth, db_session, fake):
    import uuid as _uuid
    client.put("/api/v1/profile", json=PROFILE, headers=auth)
    r = client.post("/api/v1/tailor/quick", data={"job_description": JD, "pages": "1"}, headers=auth)
    assert r.status_code == 201, r.text
    t = r.json()
    assert t["job_id"] and t["status"] == "building"
    # the build runs before the queued job reading: it reads the job itself, once
    s = db_session()
    assert tailoring.build_task({"id": t["id"]}, s)["status"] == "ready"
    run_all(db_session)
    assert fake["calls"].count("extract_job") == 1
    out = client.get(f"/api/v1/tailor/{t['id']}", headers=auth).json()
    assert out["ats_after"]["missing"] == ["Kubernetes"] and out["job_title"]
    jobs = client.get("/api/v1/jobs?source=mine", headers=auth).json()
    assert any(j["id"] == t["job_id"] for j in jobs["items"])  # saved to the user's jobs too
    assert s.get(TailoredResume, _uuid.UUID(t["id"])).job_id is not None
    short = client.post("/api/v1/tailor/quick", data={"job_description": "too short"}, headers=auth)
    assert short.status_code == 422


def test_quick_general_ats_resume(client, auth, db_session, fake):
    client.put("/api/v1/profile", json=PROFILE, headers=auth)
    t = client.post("/api/v1/tailor/quick", data={"pages": "1"}, headers=auth).json()
    assert t["job_id"] is None
    run_all(db_session)
    out = client.get(f"/api/v1/tailor/{t['id']}", headers=auth).json()
    assert out["status"] == "ready", out["error"]
    assert out["ats_after"]["matched"] == [] and [c["name"] for c in out["ats_after"]["checks"]][0] == "Standard sections"
    assert out["match_score"] is None and out["job_title"] is None
    assert any(x["id"] == t["id"] for x in client.get("/api/v1/tailor", headers=auth).json())
    link = client.get(f"/api/v1/tailor/{t['id']}/download?format=pdf", headers=auth)
    assert link.status_code == 200


def test_generated_files_are_not_kept(client, auth, db_session, fake):
    import uuid as _uuid
    from datetime import timedelta as _td
    jid = setup_job(client, auth, db_session)
    tid = tailor(client, auth, jid).json()["id"]
    run_all(db_session)
    s = db_session()
    tr = s.get(TailoredResume, _uuid.UUID(tid))
    pdf, content = storage.read(tr.pdf_path), tr.layout_json["content"]
    assert content["experience"] and tr.files_until is not None
    old_paths = (tr.pdf_path, tr.tex_path)

    assert tailoring.cleanup_files(s, datetime.now(timezone.utc) + _td(hours=2)) == 1
    s.refresh(tr)
    assert tr.pdf_path is None and tr.tex_path is None
    for pth in old_paths:
        assert not storage._local(pth).exists()  # gone from storage
    t = client.get(f"/api/v1/tailor/{tid}", headers=auth).json()
    assert t["status"] == "ready" and t["ats_after"] and t["changes"] is not None  # the record stays

    calls = len(fake["calls"])
    r = client.get(f"/api/v1/tailor/{tid}/download?format=pdf", headers=auth)
    assert r.status_code == 200  # rebuilt on demand
    s.refresh(tr)
    assert storage.read(tr.pdf_path) == pdf and len(fake["calls"]) == calls  # same resume, no AI call
    assert tailoring.cleanup_files(s) == 0  # fresh copy is kept for a while

    tr.layout_json = {k: v for k, v in tr.layout_json.items() if k != "content"}
    tr.pdf_path = tr.tex_path = tr.files_until = None
    s.commit()
    assert client.get(f"/api/v1/tailor/{tid}/download?format=pdf", headers=auth).status_code == 410


def test_tiny_edits_are_not_rewrites():
    o = "Implemented Redis caching, improving average API response time to 30 ms."
    s = tailoring.safe_rewrite
    assert s(o, "Implemented Redis caching, improving average API response time to 30 ms", set()) == o  # odd space
    assert s(o, "implemented **Redis** caching, improving average API response time to 30 ms", set()) == o  # case, bold
    assert s(o, "Implemented Redis caching, improving API response time to 30 ms", set()) == o  # only dropped a word
    good = "Cut average API response time to **30 ms** by implementing Redis caching"
    assert s(o, good, set()) == good
    assert s(o, None, set()) == o  # AI: no real improvement
    d = tailoring.word_diff(o, good)
    assert ["+", "Cut"] in d and any(op == "=" for op, _ in d)


def test_rewrite_must_keep_every_number():
    o = "Reduced URL redirection latency from 120 ms to 35 ms using Redis caching"
    assert tailoring.safe_rewrite(o, "Cut URL redirection latency to 35 ms using Redis caching", set()) == o
    ok = "Cut URL redirection latency from 120 ms to 35 ms with Redis caching"
    assert tailoring.safe_rewrite(o, ok, set()) == ok


def test_rewrite_cannot_claim_a_new_result():
    s = tailoring.safe_rewrite
    o = "Implemented a complete Razorpay payment workflow with webhook verification to upgrade users to Premium"
    assert s(o, "Reduced payment processing time by integrating Razorpay webhook verification to upgrade users to Premium",
             set()) == o
    o2 = "Reduced URL latency from 120 ms to 35 ms using Redis caching"
    ok = "Cut URL latency from 120 ms to 35 ms with Redis caching"
    assert s(o2, ok, set()) == ok  # same kind of claim, moved or reworded: fine
    o3 = "Configured CI/CD pipelines, cutting release time from 15 minutes to 7 minutes"
    ok3 = "Cut release time from 15 minutes to 7 minutes by configuring CI/CD pipelines"
    assert s(o3, ok3, set()) == ok3


def test_delete_generated_resume(client, auth, db_session, fake):
    import io
    import uuid as _uuid
    import docx
    jid = setup_job(client, auth, db_session)
    d = docx.Document()
    d.add_paragraph("Asha R. Data Intern at Beta. Cleaned 2 million rows with Pandas. " * 5)
    buf = io.BytesIO()
    d.save(buf)
    t = client.post("/api/v1/tailor/upload", data={"job_id": jid}, headers=auth,
                    files={"file": ("mine.docx", buf.getvalue(), "application/octet-stream")}).json()
    run_all(db_session)
    s = db_session()
    tr = s.get(TailoredResume, _uuid.UUID(t["id"]))
    pdf, upload = tr.pdf_path, tr.layout_json["upload_path"]
    used = client.get("/api/v1/tailor/quota", headers=auth).json()["used"]

    assert client.delete(f"/api/v1/tailor/{t['id']}", headers=auth).status_code == 204
    assert client.get(f"/api/v1/tailor/{t['id']}", headers=auth).status_code == 404
    assert client.get(f"/api/v1/tailor/{t['id']}/download?format=pdf", headers=auth).status_code == 404
    assert all(x["id"] != t["id"] for x in client.get("/api/v1/tailor", headers=auth).json())
    assert client.get("/api/v1/tailor/quota", headers=auth).json()["used"] == used  # no free resume back
    s.refresh(tr)
    assert not storage._local(pdf).exists() and "content" not in tr.layout_json  # generated stuff gone
    assert storage._local(upload).exists()  # the user's upload is kept and still offered
    assert [x["name"] for x in client.get("/api/v1/tailor/sources", headers=auth).json()] == ["mine.docx"]
    assert client.delete(f"/api/v1/tailor/{t['id']}", headers=auth).status_code == 404
    assert client.delete(f"/api/v1/tailor/{_uuid.uuid4()}", headers=auth).status_code == 404
