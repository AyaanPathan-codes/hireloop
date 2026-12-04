"""Step 3: LLM wrapper, resume upload/parse/apply."""
import io
import json

import docx
import httpx
import pytest

from app.core.config import get_settings
from app.schemas.resume import ParsedResume
from app.services import job_queue, llm
from app.services.resume_text import UnreadableResume, detect_kind, extract_text
from app.workers.tasks import HANDLERS

PARSED = {
    "full_name": "Asha Rao", "phone": "9999999999", "location": "Pune",
    "links": [{"label": "GitHub", "url": "github.com/asha"}, {"label": "x", "url": "javascript:alert(1)"},
              {"label": "Email", "url": "asha@example.com"}, {"label": "y", "url": "phish.example@evil.com/login"}],
    "education": [{"degree": "B.Tech CSE", "institution": "COEP", "score": "8.7 CGPA",
                   "start_date": "2022-08", "end_date": "2026"}],
    "experiences": [{"role": "Intern", "company": "Acme", "start_date": "2025-05", "end_date": None,
                     "bullets": ["Built an API", " ", "Cut latency 30%"]}],
    "projects": [{"name": "Hireloop", "bullets": ["React + FastAPI"],
                  "links": [{"label": "Live demo", "url": "https://hireloop.app"}]}],
    "skills": ["Python", "React"],
    "certifications": [{"name": "AWS Cloud Practitioner", "issuer": "AWS", "issued_on": "2025-03",
                        "url": "javascript:x"}],
    "achievements": [{"title": "Winner, Smart India Hackathon", "achieved_on": "2025"}],
    "positions": [{"role": "Tech Lead", "organization": "Coding Club", "start_date": "2024-07"}],
    "coursework": ["DBMS", "OS"],
}


def make_docx(text: str) -> bytes:
    d = docx.Document()
    for line in text.splitlines():
        d.add_paragraph(line)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


RESUME_DOCX = make_docx("Asha Rao\nPune\nB.Tech CSE, COEP\nIntern at Acme: built an API and cut latency 30%.\n" * 3)


# ---- llm.py ---------------------------------------------------------------------------------

def ollama_transport(replies):
    calls = []

    def handler(req: httpx.Request):
        calls.append(json.loads(req.content))
        return httpx.Response(200, json={"message": {"content": replies[len(calls) - 1]}})
    return httpx.MockTransport(handler), calls


def test_llm_returns_validated_object_and_sends_schema():
    t, calls = ollama_transport([json.dumps(PARSED)])
    out = llm.generate("parse_resume", ParsedResume, "resume text", transport=t)
    assert out.full_name == "Asha Rao"
    body = calls[0]
    assert body["format"]["type"] == "object" and "$defs" not in json.dumps(body["format"])
    assert "Never invent" in body["messages"][0]["content"]  # versioned prompt file is used


def test_llm_retries_once_then_fails():
    t, calls = ollama_transport(["not json", json.dumps(PARSED)])
    assert llm.generate("parse_resume", ParsedResume, "x", transport=t).full_name == "Asha Rao"
    assert len(calls) == 2

    t, calls = ollama_transport(["nope", '{"education": "wrong type"}'])
    with pytest.raises(llm.LLMError):
        llm.generate("parse_resume", ParsedResume, "x", transport=t)
    assert len(calls) == 2


def test_llm_openai_compatible_provider():
    s = get_settings().model_copy(update={"llm_provider": "openai_compat", "llm_base_url": "https://api.example/v1",
                                          "llm_api_key": "k", "llm_model": "m"})
    seen = {}

    def handler(req: httpx.Request):
        seen["url"], seen["auth"] = str(req.url), req.headers["authorization"]
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(PARSED)}}]})

    llm.generate("parse_resume", ParsedResume, "x", settings=s, transport=httpx.MockTransport(handler))
    assert seen["url"] == "https://api.example/v1/chat/completions" and seen["auth"] == "Bearer k"
    rf = seen["body"]["response_format"]
    assert rf["type"] == "json_schema" and rf["json_schema"]["strict"] is True
    root = rf["json_schema"]["schema"]
    assert root["additionalProperties"] is False and set(root["required"]) == set(root["properties"])
    assert root["properties"]["full_name"]["type"] == ["string", "null"]  # nullable without anyOf
    edu = root["properties"]["education"]["items"]
    assert edu["additionalProperties"] is False and "default" not in json.dumps(root)


# ---- text extraction ------------------------------------------------------------------------

def test_detect_kind_checks_real_bytes():
    assert detect_kind(RESUME_DOCX, "cv.docx") == "docx"
    assert detect_kind(b"%PDF-1.7 ...", "cv.pdf") == "pdf"
    assert detect_kind(b"%PDF-1.7", "cv.exe") is None
    assert detect_kind(b"MZ\x90\x00", "cv.pdf") is None  # an .exe renamed to .pdf


def test_extract_docx_and_reject_empty():
    assert "Acme" in extract_text(RESUME_DOCX, "docx")
    with pytest.raises(UnreadableResume):
        extract_text(make_docx("hi"), "docx")
    with pytest.raises(UnreadableResume):
        extract_text(b"%PDF-broken", "pdf")


# ---- endpoints ------------------------------------------------------------------------------

@pytest.fixture
def local_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "local_storage_dir", str(tmp_path))
    return tmp_path


def upload(client, auth, data=RESUME_DOCX, name="Asha Resume.docx"):
    return client.post("/api/v1/resumes", headers=auth, files={"file": (name, data, "application/octet-stream")})


def test_upload_rejects_bad_files(client, auth, local_storage):
    assert upload(client, auth, b"MZ\x90", "cv.pdf").json()["error"]["code"] == "INVALID_UPLOAD"
    big = b"%PDF" + b"0" * (5 * 1024 * 1024)
    assert upload(client, auth, big, "cv.pdf").status_code == 400


def test_upload_parse_review_apply(client, auth, local_storage, db_session, monkeypatch):
    res = upload(client, auth)
    assert res.status_code == 202 and res.json()["status"] == "parsing"
    rid = res.json()["id"]
    stored = list(local_storage.rglob("*.docx"))
    assert len(stored) == 1 and "Asha" not in stored[0].name  # user filename never used as a path

    seen = {}
    monkeypatch.setattr(llm, "generate", lambda name, schema, text: seen.update(text=text) or schema.model_validate(PARSED))
    assert job_queue.run_one(db_session(), HANDLERS)
    assert "Acme" in seen["text"]

    body = client.get(f"/api/v1/resumes/{rid}", headers=auth).json()
    assert body["status"] == "ready" and body["parsed"]["full_name"] == "Asha Rao"

    client.put("/api/v1/profile", json={"years_experience": 0.5, "phone": "1111111111", "skills": ["ReactJS", "Go"]},
               headers=auth)
    edited = {**body["parsed"], "full_name": "Asha R."}
    prof = client.post(f"/api/v1/resumes/{rid}/apply-to-profile", json=edited, headers=auth).json()
    assert prof["full_name"] == "Asha R."               # user's review wins
    assert prof["phone"] == "9999999999"
    assert float(prof["years_experience"]) == 0.5        # never guessed from the resume
    assert prof["education"][0]["start_date"] == "2022-08-01" and prof["education"][0]["end_date"] == "2026-01-01"
    assert prof["experiences"][0]["end_date"] is None
    assert [b["text"] for b in prof["experiences"][0]["bullets"]] == ["Built an API", "Cut latency 30%"]
    assert prof["links"] == [{"label": "GitHub", "url": "https://github.com/asha"},  # unsafe links dropped
                             {"label": "Email", "url": "mailto:asha@example.com"}]
    assert prof["skills"] == ["Go", "Python", "ReactJS"]  # merged, React not duplicated, Go kept
    assert prof["certifications"] == [{"name": "AWS Cloud Practitioner", "issuer": "AWS",
                                       "issued_on": "2025-03-01", "url": None}]  # unsafe url dropped
    assert prof["achievements"][0]["achieved_on"] == "2025-01-01"
    assert prof["positions"][0]["organization"] == "Coding Club" and prof["coursework"] == ["DBMS", "OS"]


def test_parse_failure_is_shown_not_retried(client, auth, local_storage, db_session, monkeypatch):
    rid = upload(client, auth).json()["id"]

    def boom(*a, **k):
        raise llm.LLMError("bad")
    monkeypatch.setattr(llm, "generate", boom)
    job_queue.run_one(db_session(), HANDLERS)
    body = client.get(f"/api/v1/resumes/{rid}", headers=auth).json()
    assert body["status"] == "failed" and "try again" in body["error"]
    assert client.post(f"/api/v1/resumes/{rid}/apply-to-profile", headers=auth).status_code == 409


def test_resumes_are_private(client, auth, make_token, local_storage):
    rid = upload(client, auth).json()["id"]
    other = {"Authorization": f"Bearer {make_token(sub='99999999-2222-3333-4444-555555555555')}"}
    assert client.get(f"/api/v1/resumes/{rid}", headers=other).status_code == 404
    assert client.post(f"/api/v1/resumes/{rid}/apply-to-profile", headers=other).status_code == 404


def test_openai_compat_retries_cut_off_json_and_sends_limits():
    s = get_settings().model_copy(update={"llm_provider": "openai_compat", "llm_base_url": "https://api.example/v1",
                                          "llm_api_key": "k", "llm_reasoning_effort": "low"})
    bodies = []

    def handler(req: httpx.Request):
        bodies.append(json.loads(req.content))
        if len(bodies) == 1:
            return httpx.Response(400, json={"error": {"code": "json_validate_failed"}})
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(PARSED)}}]})

    out = llm.generate("parse_resume", ParsedResume, "x", settings=s, transport=httpx.MockTransport(handler))
    assert out.full_name == "Asha Rao" and len(bodies) == 2
    assert bodies[0]["max_completion_tokens"] == s.llm_max_output_tokens and bodies[0]["reasoning_effort"] == "low"


def test_openai_compat_auth_error_is_not_retried():
    s = get_settings().model_copy(update={"llm_provider": "openai_compat", "llm_base_url": "https://api.example/v1"})
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(401, json={"error": {"code": "invalid_api_key"}})

    with pytest.raises(llm.LLMError, match="401"):
        llm.generate("parse_resume", ParsedResume, "x", settings=s, transport=httpx.MockTransport(handler))
    assert len(calls) == 1


def test_llm_errors_never_contain_resume_text():
    secret = "Asha-private-phone-9999"
    bad = json.dumps({"education": [{"degree": secret, "start_date": 123}]})
    t, _ = ollama_transport([bad, bad])
    with pytest.raises(llm.LLMError) as exc:
        llm.generate("parse_resume", ParsedResume, "x", transport=t)
    assert secret not in str(exc.value) and "start_date" in str(exc.value)


def test_achievement_without_title_uses_description():
    from app.services.resumes import to_profile_data
    from app.schemas.profile import ProfileOut
    parsed = ParsedResume.model_validate({"achievements": [{"description": "Solved 500+ LeetCode problems"}, {}]})
    data = to_profile_data(parsed, ProfileOut())
    assert [a.title for a in data.achievements] == ["Solved 500+ LeetCode problems"]
    assert data.achievements[0].description is None


def test_schema_keeps_fields_named_title():
    from app.schemas.job import ExtractedJob
    flat = llm._inline_refs(ExtractedJob.model_json_schema())
    assert "title" in flat["properties"] and "title" in flat["required"]
    achievement = llm._inline_refs(ParsedResume.model_json_schema())["properties"]["achievements"]["items"]
    assert "title" in achievement["properties"]
    assert not any(isinstance(v, str) for k, v in flat.items() if k == "title")  # labels dropped
