"""Read a job post from a link the user gives us (build step 4).

Order: official public APIs (Greenhouse, Lever, Ashby) -> schema.org JobPosting JSON-LD in the
page -> visible page text (the extract_job LLM finds the title). LinkedIn/Naukri/Indeed/Glassdoor
are refused (CLAUDE.md: never scrape them from the server). Every hop is SSRF-checked.
"""
import html
import json
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import parse_qs, urljoin, urlsplit

import httpx

from app.services.link_check import BlockedAddress, _check_host, _resolves_to_public_ip

TIMEOUT = httpx.Timeout(10.0, connect=5.0)
MAX_BYTES = 3 * 1024 * 1024
MAX_API_BYTES = 15 * 1024 * 1024  # Ashby returns the whole board in one response
MAX_REDIRECTS = 4
MAX_TEXT = 20_000
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; GetTailrdJobReader/1.0)",
           "Accept": "text/html,application/json;q=0.9,*/*;q=0.8"}


class JobUrlError(Exception):
    """User-facing reason; `code` tells the UI to offer the paste-text form."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass
class FetchedJob:
    description: str
    title: str | None = None
    company: str | None = None
    location: str | None = None


REFUSED_NAMES = {"linkedin.com": "LinkedIn", "naukri.com": "Naukri", "indeed.com": "Indeed", "indeed.co.in": "Indeed",
                 "glassdoor.com": "Glassdoor", "glassdoor.co.in": "Glassdoor"}


def refused_site(url: str) -> str | None:
    """'LinkedIn' etc. for sites we never fetch from the server (the user pastes the text)."""
    host = (urlsplit(url.strip()).hostname or "").lower()
    return next((name for h, name in REFUSED_NAMES.items() if host == h or host.endswith("." + h)), None)


def canonical_url(url: str) -> str:
    """One spelling per job link, so the same job isn't added twice:
    linkedin.com/jobs/search?currentJobId=123 and linkedin.com/jobs/view/some-title-123 -> linkedin.com/jobs/view/123/.
    Other links lose their query string only for known job boards (tracking parameters)."""
    url = url.strip()
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if host == "linkedin.com" or host.endswith(".linkedin.com"):
        job_id = (parse_qs(parts.query).get("currentJobId") or [None])[0]
        if not job_id and (m := re.search(r"/jobs/view/(?:[^/]*?-)?(\d{6,})", parts.path)):
            job_id = m.group(1)
        if job_id and job_id.isdigit():
            return f"https://www.linkedin.com/jobs/view/{job_id}/"
    if refused_site(url) or host in ("boards.greenhouse.io", "job-boards.greenhouse.io", "jobs.lever.co", "jobs.ashbyhq.com"):
        return f"{parts.scheme}://{host}{parts.path.rstrip('/')}"
    return url


# ---- HTML -> text ---------------------------------------------------------------------------

BLOCK_TAGS = {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article"}
SKIP_TAGS = {"script", "style", "noscript", "svg", "nav", "header", "footer", "form", "button", "iframe", "template"}


class _TextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0
        self.json_ld: list[str] = []
        self._in_ld = False
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "script" and ("type", "application/ld+json") in [(k, (v or "").lower()) for k, v in attrs]:
            self._in_ld = True
        if tag == "title":
            self._in_title = True
        if tag in SKIP_TAGS:
            self.skip += 1
        elif tag in BLOCK_TAGS:
            self.parts.append("\n- " if tag == "li" else "\n")

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_ld = False
        if tag == "title":
            self._in_title = False
        if tag in SKIP_TAGS and self.skip:
            self.skip -= 1
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_ld:
            self.json_ld.append(data)
        elif self._in_title:
            self.title += data
        elif not self.skip:
            self.parts.append(data)


def _clean(text: str) -> str:
    lines = [re.sub(r"[ \t\u00a0]+", " ", l).strip() for l in text.splitlines()]
    out = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return out.replace("\n- \n", "\n")[:MAX_TEXT]


def html_to_text(markup: str) -> str:
    p = _TextParser()
    p.feed(markup)
    return _clean("".join(p.parts))


# ---- fetching -------------------------------------------------------------------------------

def _get(client: httpx.Client, url: str, resolver, max_bytes: int = MAX_BYTES) -> httpx.Response:
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        _check_host(current, resolver)
        with client.stream("GET", current) as res:
            if res.is_redirect and "location" in res.headers:
                current = urljoin(current, res.headers["location"])
                continue
            body = b""
            for chunk in res.iter_bytes():
                body += chunk
                if len(body) > max_bytes:
                    raise JobUrlError("FETCH_FAILED", "That page is too large to read.")
            res._content = body  # noqa: SLF001 - keep the bytes we already read
            return res
    raise JobUrlError("FETCH_FAILED", "That link redirects too many times.")


def _json(client, url, resolver) -> dict | list:
    res = _get(client, url, resolver, MAX_API_BYTES)
    if res.status_code == 404:
        raise JobUrlError("FETCH_FAILED", "This job post was not found. It may have been closed.")
    if res.status_code >= 400:
        raise JobUrlError("FETCH_FAILED", f"The job site returned an error ({res.status_code}).")
    return res.json()


def _greenhouse(client, board, job_id, resolver) -> FetchedJob:
    d = _json(client, f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{job_id}", resolver)
    return FetchedJob(description=html_to_text(html.unescape(d.get("content") or "")), title=d.get("title"),
                      company=d.get("company_name"), location=(d.get("location") or {}).get("name"))


def _lever(client, company, job_id, resolver) -> FetchedJob:
    d = _json(client, f"https://api.lever.co/v0/postings/{company}/{job_id}", resolver)
    parts = [d.get("descriptionPlain") or ""]
    for lst in d.get("lists") or []:
        parts.append(f"\n{lst.get('text', '')}\n{html_to_text(lst.get('content') or '')}")
    parts.append(d.get("additionalPlain") or "")
    return FetchedJob(description=_clean("\n".join(parts)), title=d.get("text"),
                      location=(d.get("categories") or {}).get("location"))


def _ashby(client, org, job_id, resolver) -> FetchedJob:
    d = _json(client, f"https://api.ashbyhq.com/posting-api/job-board/{org}", resolver)
    job = next((j for j in d.get("jobs", []) if j.get("id") == job_id), None)
    if job is None:
        raise JobUrlError("FETCH_FAILED", "This job post was not found. It may have been closed.")
    text = job.get("descriptionPlain") or html_to_text(job.get("descriptionHtml") or "")
    return FetchedJob(description=_clean(text), title=job.get("title"), location=job.get("location"))


def _from_json_ld(blocks: list[str]) -> FetchedJob | None:
    def postings(node):
        if isinstance(node, list):
            for n in node:
                yield from postings(n)
        elif isinstance(node, dict):
            t = node.get("@type")
            if t == "JobPosting" or (isinstance(t, list) and "JobPosting" in t):
                yield node
            yield from postings(node.get("@graph", []))

    for raw in blocks:
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        for p in postings(data):
            desc = html_to_text(html.unescape(str(p.get("description") or "")))
            if len(desc) < 100:
                continue
            org = p.get("hiringOrganization")
            loc = p.get("jobLocation")
            loc = loc[0] if isinstance(loc, list) and loc else loc
            addr = loc.get("address") if isinstance(loc, dict) else None
            city = addr.get("addressLocality") if isinstance(addr, dict) else None
            return FetchedJob(description=desc, title=p.get("title"),
                              company=org.get("name") if isinstance(org, dict) else None, location=city)
    return None


def _generic(client, url, resolver) -> FetchedJob:
    res = _get(client, url, resolver)
    if res.status_code >= 400:
        raise JobUrlError("FETCH_FAILED", f"The page returned an error ({res.status_code}).")
    if "html" not in res.headers.get("content-type", "html"):
        raise JobUrlError("FETCH_FAILED", "That link is not a web page.")
    parser = _TextParser()
    parser.feed(res.text)
    found = _from_json_ld(parser.json_ld)
    if found:
        return found
    text = _clean("".join(parser.parts))
    if len(text) < 200:
        raise JobUrlError("NEEDS_PASTE", "This page loads its content in the browser, so we can't read it. "
                                         "Paste the job description instead.")
    title = html.unescape(parser.title).split("|")[0].strip()[:300] or None
    return FetchedJob(description=text, title=None if title and len(title.split()) > 12 else title)


def fetch(url: str, transport: httpx.BaseTransport | None = None, resolver=_resolves_to_public_ip) -> FetchedJob:
    url = url.strip()
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise JobUrlError("INVALID_URL", "Enter a link that starts with http:// or https://")
    host = parts.hostname.lower()
    if site := refused_site(url):
        raise JobUrlError("NEEDS_PASTE", f"{site} doesn't allow apps to read its job pages. "
                                         "Open the job, copy the description and paste it here.")
    segs = [s for s in parts.path.split("/") if s]
    try:
        with httpx.Client(timeout=TIMEOUT, headers=HEADERS, follow_redirects=False, transport=transport) as c:
            if host in ("boards.greenhouse.io", "job-boards.greenhouse.io") and len(segs) >= 3 and segs[1] == "jobs":
                job = _greenhouse(c, segs[0], segs[2], resolver)
            elif host == "jobs.lever.co" and len(segs) >= 2:
                job = _lever(c, segs[0], segs[1], resolver)
            elif host == "jobs.ashbyhq.com" and len(segs) >= 2:
                job = _ashby(c, segs[0], segs[1], resolver)
            else:
                job = _generic(c, url, resolver)
    except BlockedAddress:
        raise JobUrlError("INVALID_URL", "That link doesn't point to a public website.")
    except httpx.TimeoutException:
        raise JobUrlError("FETCH_FAILED", "The job site took too long to answer. Try again or paste the text.")
    except (httpx.HTTPError, ValueError):
        raise JobUrlError("FETCH_FAILED", "We couldn't open that link. Paste the job description instead.")
    if len(job.description) < 50:
        raise JobUrlError("NEEDS_PASTE", "We couldn't find a job description on that page. Paste it instead.")
    clip = lambda v, n: (v or "").strip()[:n] or None
    return FetchedJob(description=job.description[:MAX_TEXT], title=clip(job.title, 300),
                      company=clip(job.company, 200), location=clip(job.location, 200))
