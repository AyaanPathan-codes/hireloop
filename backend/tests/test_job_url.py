"""Reading a job from a link: job-board APIs, JSON-LD, page text, refusals, SSRF."""
import json

import httpx
import pytest

from app.services import job_url
from app.services.job_url import JobUrlError, fetch

DESC = "<p>Build payment APIs.</p><ul><li>Python or Go</li><li>SQL</li></ul><p>0-2 years of experience.</p>" * 3
public = lambda host: True


def transport(routes: dict):
    def handler(req: httpx.Request):
        body = routes.get(str(req.url))
        if body is None:
            return httpx.Response(404)
        if isinstance(body, httpx.Response):
            return body
        if isinstance(body, (dict, list)):
            return httpx.Response(200, json=body)
        return httpx.Response(200, text=body, headers={"content-type": "text/html; charset=utf-8"})
    return httpx.MockTransport(handler)


def test_greenhouse_api():
    t = transport({"https://boards-api.greenhouse.io/v1/boards/acme/jobs/123": {
        "title": "Backend Engineer", "company_name": "Acme", "location": {"name": "Pune"},
        "content": DESC.replace("<", "&lt;").replace(">", "&gt;")}})
    job = fetch("https://job-boards.greenhouse.io/acme/jobs/123", transport=t, resolver=public)
    assert (job.title, job.company, job.location) == ("Backend Engineer", "Acme", "Pune")
    assert "- Python or Go" in job.description and "<" not in job.description


def test_lever_api():
    t = transport({"https://api.lever.co/v0/postings/acme/abc-1": {
        "text": "SDE 1", "categories": {"location": "Bengaluru"}, "descriptionPlain": "Build payment APIs. " * 5,
        "lists": [{"text": "Requirements", "content": "<li>Python</li><li>SQL</li>"}], "additionalPlain": ""}})
    job = fetch("https://jobs.lever.co/acme/abc-1", transport=t, resolver=public)
    assert job.title == "SDE 1" and "Requirements" in job.description and "- SQL" in job.description


def test_ashby_api_and_closed_job():
    board = {"jobs": [{"id": "j1", "title": "Data Analyst", "location": "Remote", "descriptionPlain": "Analyse data. " * 10}]}
    t = transport({"https://api.ashbyhq.com/posting-api/job-board/acme": board})
    assert fetch("https://jobs.ashbyhq.com/acme/j1", transport=t, resolver=public).title == "Data Analyst"
    with pytest.raises(JobUrlError, match="not found"):
        fetch("https://jobs.ashbyhq.com/acme/gone", transport=t, resolver=public)


def test_company_page_with_json_ld():
    ld = {"@context": "https://schema.org", "@graph": [{"@type": "JobPosting", "title": "ML Intern",
          "description": DESC, "hiringOrganization": {"name": "Beta"},
          "jobLocation": {"address": {"addressLocality": "Hyderabad"}}}]}
    page = f'<html><head><script type="application/ld+json">{json.dumps(ld)}</script></head><body>menu</body></html>'
    job = fetch("https://careers.beta.in/jobs/7", transport=transport({"https://careers.beta.in/jobs/7": page}),
                resolver=public)
    assert (job.title, job.company, job.location) == ("ML Intern", "Beta", "Hyderabad")


def test_company_page_plain_text_skips_scripts_and_nav():
    page = ("<html><head><title>Frontend Developer | Gamma Careers</title><script>var secret=1</script></head>"
            f"<body><nav>Home About</nav><main>{DESC}</main><footer>(c) Gamma</footer></body></html>")
    job = fetch("https://gamma.dev/careers/fe", transport=transport({"https://gamma.dev/careers/fe": page}),
                resolver=public)
    assert job.title == "Frontend Developer"
    assert "Build payment APIs." in job.description
    assert "secret" not in job.description and "Home About" not in job.description and "(c) Gamma" not in job.description


def test_javascript_only_page_asks_for_paste():
    page = '<html><body><div id="root"></div><script src="/app.js"></script></body></html>'
    with pytest.raises(JobUrlError) as e:
        fetch("https://spa.example.com/job/1", transport=transport({"https://spa.example.com/job/1": page}),
              resolver=public)
    assert e.value.code == "NEEDS_PASTE"


@pytest.mark.parametrize("url", ["https://www.linkedin.com/jobs/view/123", "https://www.naukri.com/job-listings-x",
                                 "https://in.indeed.com/viewjob?jk=1"])
def test_refused_sites(url):
    with pytest.raises(JobUrlError) as e:
        fetch(url, transport=transport({}), resolver=public)
    assert e.value.code == "NEEDS_PASTE"


def test_ssrf_blocked_including_redirects():
    with pytest.raises(JobUrlError) as e:
        fetch("http://169.254.169.254/latest", transport=transport({}), resolver=lambda h: False)
    assert e.value.code == "INVALID_URL"
    redirect = httpx.Response(302, headers={"location": "http://internal.local/admin"})
    t = transport({"https://ok.example.com/job": redirect})
    with pytest.raises(JobUrlError) as e:
        fetch("https://ok.example.com/job", transport=t, resolver=lambda h: h == "ok.example.com")
    assert e.value.code == "INVALID_URL"


def test_bad_scheme():
    with pytest.raises(JobUrlError) as e:
        fetch("javascript:alert(1)", transport=transport({}), resolver=public)
    assert e.value.code == "INVALID_URL"


def test_endpoint_creates_job_once_per_link(client, auth, monkeypatch):
    calls = []

    def fake_fetch(url):
        calls.append(url)
        return job_url.FetchedJob(description="Backend Engineer at Acme. Python, SQL. 0-1 years of experience. " * 2,
                                  title="Backend Engineer", company="Acme")
    monkeypatch.setattr(job_url, "fetch", fake_fetch)
    body = {"url": "https://jobs.lever.co/acme/abc-1"}
    first = client.post("/api/v1/jobs/from-url", json=body, headers=auth)
    assert first.status_code == 201
    assert first.json()["title"] == "Backend Engineer" and first.json()["source_url"] == body["url"]
    assert first.json()["experience_label"] == "fresher"
    again = client.post("/api/v1/jobs/from-url", json=body, headers=auth)
    assert again.json()["id"] == first.json()["id"] and len(calls) == 1


def test_endpoint_error_shape(client, auth):
    res = client.post("/api/v1/jobs/from-url", json={"url": "https://www.linkedin.com/jobs/view/1"}, headers=auth)
    assert res.status_code == 422 and res.json()["error"]["code"] == "NEEDS_PASTE"


@pytest.mark.parametrize("url,expected", [
    ("https://www.linkedin.com/jobs/view/4012345678/?refId=abc&trackingId=x", "https://www.linkedin.com/jobs/view/4012345678/"),
    ("https://in.linkedin.com/jobs/view/backend-developer-at-acme-4012345678?trk=public", "https://www.linkedin.com/jobs/view/4012345678/"),
    ("https://www.linkedin.com/jobs/search/?currentJobId=4012345678&keywords=python", "https://www.linkedin.com/jobs/view/4012345678/"),
    ("https://www.naukri.com/job-listings-sde-acme-pune-0-to-2-years-031224500123?src=jobsearchDesk", "https://www.naukri.com/job-listings-sde-acme-pune-0-to-2-years-031224500123"),
    ("https://jobs.lever.co/acme/abc-1/?lever-source=LinkedIn", "https://jobs.lever.co/acme/abc-1"),
    ("https://careers.acme.in/job?id=7", "https://careers.acme.in/job?id=7"),  # unknown sites keep their query
])
def test_canonical_url(url, expected):
    assert job_url.canonical_url(url) == expected


def test_refused_site_names():
    assert job_url.refused_site("https://in.linkedin.com/jobs/view/1") == "LinkedIn"
    assert job_url.refused_site("https://www.naukri.com/job-listings-x") == "Naukri"
    assert job_url.refused_site("https://jobs.lever.co/a/b") is None


def test_pasted_text_with_same_linkedin_link_is_one_job(client, auth):
    desc = "Backend Developer at Acme, Pune. Python, Django, PostgreSQL. 0-2 years of experience required. " * 2
    a = client.post("/api/v1/jobs/manual", headers=auth, json={
        "description": desc, "source_url": "https://www.linkedin.com/jobs/view/4012345678/?trk=a"}).json()
    b = client.post("/api/v1/jobs/manual", headers=auth, json={
        "description": desc + " (copied again)", "source_url": "https://www.linkedin.com/jobs/search/?currentJobId=4012345678"}).json()
    assert a["id"] == b["id"] and a["source_url"] == "https://www.linkedin.com/jobs/view/4012345678/"
