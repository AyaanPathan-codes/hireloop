"""ATS score: how well a resume's text would do in an applicant tracking system, with or without a job.

Rule-based and instant (no AI): the same checks for the job page (your profile vs the job), a tailored
resume (before vs after) and the standalone checker (pasted or uploaded resume, optional job description).

With a job, out of 100:
  keywords 45   the job's skills found in the resume (required count double)
  wording 15    of those, written the way the job writes them ("PostgreSQL", not only "Postgres")
  sections 10   experience or projects, education, skills headings
  contact 10    email, phone, LinkedIn or GitHub
  impact 10     bullets with numbers (30%+ is good)
  length 10     roughly one to two pages of text
Without a job, sections, contact, impact and length are 25 each.
"""
import re
from dataclasses import dataclass, field

from app.services import matching

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(\+?\d[\d\s-]{8,}\d)")
SECTIONS = {
    "experience": re.compile(r"\b(experience|internships?|work history|employment)\b", re.I),
    "projects": re.compile(r"\bprojects?\b", re.I),
    "education": re.compile(r"\beducation\b", re.I),
    "skills": re.compile(r"\b(skills|technologies|tech stack)\b", re.I),
}


@dataclass
class Check:
    name: str
    ok: bool
    points: int
    out_of: int
    detail: str
    fix: str | None = None


@dataclass
class AtsResult:
    score: int
    checks: list[Check] = field(default_factory=list)
    matched: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)  # required first
    reworded: list[str] = field(default_factory=list)  # found, but not in the job's wording


@dataclass
class JobTerms:
    required: list[str]
    nice: list[str] = field(default_factory=list)


def _keys(text: str) -> set[str]:
    words = set(matching._ngrams(text))
    # short skills ("Go", "C", "R", "AI") only count as their own token
    words |= {matching.key(t) for t in re.findall(r"(?<![A-Za-z0-9])([A-Za-z][A-Za-z+#]{0,2})(?![A-Za-z0-9])", text)}
    return words


def score(text: str, job: JobTerms | None = None, bullets: list[str] | None = None) -> AtsResult:
    text = text or ""
    keys = _keys(text)
    lower = text.lower()
    checks: list[Check] = []
    res = AtsResult(0)

    if job is not None and (job.required or job.nice):
        weights = [(s, 2) for s in job.required] + [(s, 1) for s in job.nice]
        total = sum(w for _, w in weights)
        got = exact = 0
        for name, w in weights:
            alts = [name] + [x for x in re.split(r"\s*/\s*|\s+or\s+", name) if x.strip() and x != name]
            if any(matching.key(a) in keys for a in alts):
                got += w
                res.matched.append(name)
                if any(a.lower() in lower for a in alts):
                    exact += w
                else:
                    res.reworded.append(name)
            else:
                res.missing.append(name)
        kw = round(45 * got / total)
        checks.append(Check("Job keywords", got / total >= 0.7, kw, 45,
                            f"{len(res.matched)} of {len(weights)} skills from the job are on the resume.",
                            None if not res.missing else
                            "Missing: " + ", ".join(res.missing[:8]) + ". Add only the ones you have really used."))
        wd = round(15 * exact / got) if got else 0
        checks.append(Check("Job's wording", not res.reworded, wd, 15,
                            "Skills are written the way the job writes them." if not res.reworded else
                            f"{len(res.reworded)} skills are written differently from the job.",
                            None if not res.reworded else
                            "Use the job's spelling for: " + ", ".join(res.reworded[:6]) + "."))
        weight = 10
    else:
        weight = 25

    found = {k for k, rx in SECTIONS.items() if rx.search(text)}
    has_work = bool(found & {"experience", "projects"})
    sec_ok = has_work and {"education", "skills"} <= found
    missing_sec = [n for n, ok in (("Experience or Projects", has_work), ("Education", "education" in found),
                                   ("Skills", "skills" in found)) if not ok]
    sec_pts = round(weight * (3 - len(missing_sec)) / 3)
    checks.append(Check("Standard sections", sec_ok, sec_pts, weight,
                        "Has the headings ATS look for." if sec_ok else "Missing headings: " + ", ".join(missing_sec) + ".",
                        None if sec_ok else "Use plain headings: Experience, Projects, Education, Skills."))

    has_email, has_phone = bool(EMAIL.search(text)), bool(PHONE.search(text))
    has_link = any(w in lower for w in ("linkedin", "github"))
    n = sum((has_email, has_phone, has_link))
    checks.append(Check("Contact details", n == 3, round(weight * n / 3), weight,
                        "Email, phone and a LinkedIn or GitHub link are there." if n == 3 else
                        "Missing: " + ", ".join(x for x, ok in (("email", has_email), ("phone", has_phone),
                                                                ("LinkedIn or GitHub", has_link)) if not ok) + ".",
                        None if n == 3 else "Put them in the header as plain text."))

    lines = bullets if bullets is not None else [l for l in text.splitlines() if len(l.split()) >= 6]
    with_numbers = sum(1 for l in lines if re.search(r"\d", l))
    share = with_numbers / len(lines) if lines else 0
    checks.append(Check("Measurable impact", share >= 0.3, round(weight * min(1, share / 0.3)), weight,
                        f"{with_numbers} of {len(lines)} bullets have a number.",
                        None if share >= 0.3 else "Add real numbers where you have them: users, time saved, % faster."))

    words = len(re.findall(r"\w+", text))
    good_len = 250 <= words <= 1100
    len_pts = weight if good_len else round(weight * (words / 250 if words < 250 else max(0, 1 - (words - 1100) / 1100)))
    checks.append(Check("Length", good_len, len_pts, weight, f"About {words} words.",
                        None if good_len else ("Too short: add projects, bullets or skills." if words < 250
                                               else "Too long: keep it to 1-2 pages.")))

    res.checks = checks
    res.score = max(0, min(100, sum(c.points for c in checks)))
    return res


# ---- turning resumes into text ------------------------------------------------------------------

def engine_text(prof: dict) -> tuple[str, list[str]]:
    """Text of a resume_engine profile as an ATS would read it from the PDF, and its bullets."""
    h = prof.get("header", {})
    parts = [h.get("name", ""), h.get("headline", ""), h.get("location", ""), h.get("phone", ""), h.get("email", "")]
    parts += [f"{l.get('label', '')} {l.get('url', '')}" for l in h.get("links", [])]
    bullets: list[str] = []
    if prof.get("summary"):
        parts += ["Summary", prof["summary"]]
    if prof.get("skills"):
        parts.append("Technical Skills")
        parts += [f"{r['label']}: {', '.join(r['items'])}" for r in prof["skills"]]
    for sec, title, name in (("experience", "Experience", "role"), ("projects", "Projects", "name")):
        if prof.get(sec):
            parts.append(title)
            for e in prof[sec]:
                parts.append(" ".join(str(x) for x in (e.get(name), e.get("company", ""), " ".join(e.get("tech", []))) if x))
                for b in e.get("bullets", []):
                    t = (b["text"] if isinstance(b, dict) else b).replace("**", "")
                    bullets.append(t)
                    parts.append(t)
    if prof.get("education"):
        parts.append("Education")
        parts += [f"{e.get('degree', '')} {e.get('institution', '')} {e.get('score', '')}" for e in prof["education"]]
    if prof.get("achievements"):
        parts.append("Certifications & Achievements")
        parts += list(prof["achievements"])
    return "\n".join(p for p in parts if p), bullets


def to_dict(r: AtsResult) -> dict:
    return {"score": r.score, "matched": r.matched, "missing": r.missing, "reworded": r.reworded,
            "checks": [c.__dict__ for c in r.checks]}
