"""ATS score: how well a resume's text would do in an applicant tracking system, with or without a job.

Rule-based and instant (no AI): the same checks for the job page (your profile vs the job), a tailored
resume (before vs after) and the standalone checker (pasted or uploaded resume, optional job description).

With a job, out of 100:
  keywords 35   the job's skills found in the resume (required count double)
  wording 10    of those, written the way the job writes them ("PostgreSQL", not only "Postgres")
  sections 10   experience or projects, education, skills headings
  contact 5     email, phone, LinkedIn or GitHub
  impact 15     bullets with a number (6 in 10 for full points)
  verbs 10      bullets that open with a strong action verb (9 in 10); the same verb 3+ times loses points
  bullets 5     bullets of 8-35 words (9 in 10)
  language 5    no "I"/"my" and no filler ("hardworking", "responsible for")
  length 5      roughly one to two pages of text
Without a job: sections 10, contact 10, impact 20, verbs 20, bullets 15, language 10, length 15.
Every check says why it matters and, when it isn't full, how to fix it, with lines from the resume.
"""
import re
from collections import Counter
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
BULLET = re.compile(r"^\s*[•●▪◦‣∙·*\-–—»►■➢✓]\s*")
WEAK_STARTS = {
    "responsible", "worked", "work", "working", "helped", "helping", "assisted", "assisting", "involved",
    "participated", "handled", "did", "was", "were", "am", "is", "i", "my", "tasked", "duties", "made", "used",
    "using", "got", "learned", "learnt", "tried", "attended", "part",
}
STRONG = set("""
achieved accelerated added analyzed architected audited authored automated boosted built captured championed
coached collaborated configured consolidated constructed containerized converted coordinated created cut
debugged decreased defined delivered deployed designed developed devised diagnosed directed doubled drove
eliminated enabled engineered enhanced established evaluated executed expanded extended facilitated
founded generated grew guided halved identified implemented improved increased initiated integrated
introduced launched led lowered maintained managed mentored merged migrated minimized modeled modernized
monitored negotiated optimized orchestrated organized overhauled owned partnered pioneered planned
presented prioritized produced profiled programmed prototyped published raised rebuilt redesigned reduced
refactored released replaced researched resolved restructured revamped saved scaled secured shipped
simplified solved spearheaded standardized streamlined strengthened supported tested trained transformed
tripled troubleshot tuned unified upgraded validated visualized won wrote
""".split())
FILLER = [
    "responsible for", "duties included", "hardworking", "hard-working", "team player", "go-getter",
    "self-motivated", "detail-oriented", "results-driven", "passionate about", "think outside the box",
    "synergy", "various", "etc.", "dynamic individual", "quick learner",
]
PRONOUN = re.compile(r"\b(I|I'm|I've|me|my|myself)\b")

WHY = {
    "Job keywords": "Recruiters search the ATS for the job's skills, and most ATS rank resumes by how many "
                    "they find. This counts most.",
    "Job's wording": "Many ATS match words exactly, so \"Postgres\" may not count for \"PostgreSQL\".",
    "Standard sections": "ATS split a resume by its headings. Unusual headings can leave whole sections unread.",
    "Contact details": "The ATS fills your candidate record from the header, and a recruiter needs a way to reach you.",
    "Measurable impact": "Numbers show the size of your work. Recruiters skim for them, and they make bullets stand out.",
    "Action verbs": "Bullets that open with a strong verb read as things you did, not duties you had.",
    "Bullet length": "Bullets of one or two lines get read. Long blocks get skipped, and very short ones say too little.",
    "Clear language": "Resumes are written without \"I\" or \"my\", and filler words take space without proving anything.",
    "Length": "One page for freshers, up to two with 2+ years. Too short looks empty, too long gets skimmed.",
}


@dataclass
class Check:
    name: str
    ok: bool
    points: int
    out_of: int
    detail: str
    fix: str | None = None
    why: str = ""
    examples: list[str] = field(default_factory=list)  # lines from the resume to fix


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


WORK_HEADING = re.compile(r"^(work |professional |relevant )?(experience|internships?|projects?|employment|work history)"
                          r"( and \w+)?\s*:?$", re.I)
OTHER_HEADING = re.compile(r"^(education|skills|technical skills|summary|profile|objective|certifications?|achievements?"
                           r"|awards|courses|coursework|positions? of responsibility|extra.?curricular|activities|"
                           r"languages|interests|hobbies|publications|certifications? (&|and) achievements)\s*:?$", re.I)
YEAR = re.compile(  # a date as entries show it: "Jun 2024", "2022 - 2026", "- Present", or a year ending the line
    r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s*'?((19|20)\d{2}|\d{2})\b"
    r"|\b(19|20)\d{2}\s*[-–—]|[-–—]\s*((19|20)\d{2}|present|current)\b|\b(19|20)\d{2}\s*$", re.I)


def bullets_of(text: str) -> list[str]:
    """The bullets of a resume's text, from its Experience and Projects sections (the whole text when it has
    no such headings). A PDF wraps long bullets: a line joins the bullet above when it starts in lowercase, or
    when that bullet hasn't ended a sentence and the line isn't a new entry (no date, no "|").
    Without bullet marks, lines of 6+ words count."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    marked = sum(1 for l in lines if BULLET.match(l)) >= 3
    sectioned = any(WORK_HEADING.match(l) for l in lines)
    in_work = not sectioned
    out: list[str] = []
    in_bullet = False
    for l in lines:
        if WORK_HEADING.match(l):
            in_work, in_bullet = True, False
            continue
        if OTHER_HEADING.match(l):
            in_work, in_bullet = (not sectioned), False
            continue
        if not in_work:
            continue
        starts_low = l[0].islower() or l[0].isdigit() or l[0] in "(&,%"
        open_sentence = bool(out) and out[-1][-1:] not in ".!?"
        new_entry = bool(YEAR.search(l)) or "|" in l
        if marked and BULLET.match(l):
            out.append(BULLET.sub("", l))
            in_bullet = True
        elif in_bullet and out and (starts_low or (marked and open_sentence and not new_entry)):
            out[-1] = f"{out[-1]} {l}"
        elif not marked and len(l.split()) >= 6 and not new_entry:
            out.append(l)
            in_bullet = True
        else:
            in_bullet = False
    return [b for b in out if len(b.split()) >= 3]


def _first_word(b: str) -> str:
    m = re.match(r"[A-Za-z']+", b.strip())
    return m.group(0).lower() if m else ""


def _short(b: str, n: int = 110) -> str:
    return b if len(b) <= n else b[: n - 1].rsplit(" ", 1)[0] + "…"


def _pts(weight: int, share: float, lo: float = 0.0, hi: float = 1.0) -> int:
    """Points for a share: none at `lo` or below, full at `hi` or above, a straight line between."""
    return round(weight * max(0.0, min(1.0, (share - lo) / (hi - lo))))


def _keyword_checks(res: AtsResult, job: JobTerms, keys: set[str], lower: str) -> list[Check]:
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
    return [
        Check("Job keywords", got / total >= 0.7, round(35 * got / total), 35,
              f"{len(res.matched)} of {len(weights)} skills from the job are on the resume (required ones count double).",
              None if not res.missing else
              "Missing: " + ", ".join(res.missing[:8]) + ". Add only the ones you have really used, "
              "in a bullet that shows where."),
        Check("Job's wording", not res.reworded, round(10 * exact / got) if got else 0, 10,
              "Skills are written the way the job writes them." if not res.reworded else
              f"{len(res.reworded)} skills are written differently from the job.",
              None if not res.reworded else "Use the job's spelling for: " + ", ".join(res.reworded[:6]) + "."),
    ]


def score(text: str, job: JobTerms | None = None, bullets: list[str] | None = None) -> AtsResult:
    text = text or ""
    lower = text.lower()
    res = AtsResult(0)
    with_job = job is not None and bool(job.required or job.nice)
    W = (dict(sections=10, contact=5, impact=15, verbs=10, bullets=5, language=5, length=5) if with_job else
         dict(sections=10, contact=10, impact=20, verbs=20, bullets=15, language=10, length=15))
    checks = _keyword_checks(res, job, _keys(text), lower) if with_job else []

    # sections
    w = W["sections"]
    found = {k for k, rx in SECTIONS.items() if rx.search(text)}
    has_work = bool(found & {"experience", "projects"})
    missing_sec = [n for n, ok in (("Experience or Projects", has_work), ("Education", "education" in found),
                                   ("Skills", "skills" in found)) if not ok]
    checks.append(Check("Standard sections", not missing_sec, _pts(w, (3 - len(missing_sec)) / 3), w,
                        "Has the headings ATS look for: experience or projects, education and skills."
                        if not missing_sec else "Missing headings: " + ", ".join(missing_sec) + ".",
                        None if not missing_sec else "Use plain headings: Experience, Projects, Education, Skills."))

    # contact
    w = W["contact"]
    has_email, has_phone = bool(EMAIL.search(text)), bool(PHONE.search(text))
    has_link = any(x in lower for x in ("linkedin", "github"))
    n = sum((has_email, has_phone, has_link))
    checks.append(Check("Contact details", n == 3, _pts(w, n / 3), w,
                        "Email, phone and a LinkedIn or GitHub link are there." if n == 3 else
                        "Missing: " + ", ".join(x for x, ok in (("email", has_email), ("phone", has_phone),
                                                                ("LinkedIn or GitHub", has_link)) if not ok) + ".",
                        None if n == 3 else "Put them in the header as plain text, not in an image or icon."))

    lines = bullets if bullets is not None else bullets_of(text)
    lines = [l.replace("**", "").strip() for l in lines if l and l.strip()]
    nb = len(lines)
    none = "No bullets found. Write your experience and projects as bullet points."

    # impact: numbers
    w = W["impact"]
    no_num = [l for l in lines if not re.search(r"\d", l)]
    share = (nb - len(no_num)) / nb if nb else 0
    checks.append(Check("Measurable impact", share >= 0.6, _pts(w, share, 0, 0.6), w,
                        f"{nb - len(no_num)} of {nb} bullets have a number." if nb else none,
                        None if share >= 0.6 else
                        "Add real numbers where you have them: users, requests a second, time saved, % faster, "
                        "team size. Aim for 6 in 10 bullets.",
                        examples=[_short(l) for l in sorted(no_num, key=len, reverse=True)[:3]] if share < 0.6 else []))

    # action verbs
    w = W["verbs"]
    firsts = [_first_word(l) for l in lines]
    strong = [f in STRONG or (f.endswith("ed") and len(f) > 4 and f not in WEAK_STARTS) for f in firsts]
    repeats = {v: c for v, c in Counter(f for f, ok in zip(firsts, strong) if ok).items() if c >= 3}
    vshare = sum(strong) / nb if nb else 0
    vpts = max(0, _pts(w, vshare, 0.3, 0.9) - round(w * 0.15) * len(repeats))
    vfix = []
    if vshare < 0.9:
        vfix.append("Open each bullet with what you did: Built, Led, Reduced, Automated, Designed. "
                    "Replace openings like \"Responsible for\" and \"Worked on\".")
    if repeats:
        vfix.append("Vary your verbs: " + ", ".join(f"\"{v.capitalize()}\" opens {c} bullets" for v, c in
                                                     sorted(repeats.items(), key=lambda x: -x[1])) + ".")
    checks.append(Check("Action verbs", nb > 0 and vshare >= 0.9 and not repeats, vpts, w,
                        f"{sum(strong)} of {nb} bullets open with a strong verb." if nb else none,
                        " ".join(vfix) or None,
                        examples=[_short(l) for l, ok in zip(lines, strong) if not ok][:3]))

    # bullet length
    w = W["bullets"]
    bad = [l for l in lines if not 8 <= len(l.split()) <= 35]
    bshare = (nb - len(bad)) / nb if nb else 0
    checks.append(Check("Bullet length", bshare >= 0.9, _pts(w, bshare, 0.5, 0.9), w,
                        f"{nb - len(bad)} of {nb} bullets are one to two lines (8-35 words)." if nb else none,
                        None if bshare >= 0.9 else
                        "Split long bullets into two results, and give short ones a what, how and result.",
                        examples=[f"{_short(l)} ({len(l.split())} words)" for l in bad[:3]] if bshare < 0.9 else []))

    # clear language
    w = W["language"]
    hits = [f for f in FILLER if f in lower]
    pron = sorted({m.group(0) for m in PRONOUN.finditer(text)})
    n_issues = len(hits) + (1 if pron else 0)
    checks.append(Check("Clear language", n_issues == 0, _pts(w, 1 - n_issues / 4), w,
                        "No \"I\"/\"my\" and no filler words." if n_issues == 0 else
                        "Found: " + ", ".join([f"\"{p}\"" for p in pron] + [f"\"{h}\"" for h in hits]) + ".",
                        None if n_issues == 0 else
                        "Drop \"I\" and \"my\" and start with the verb. Replace filler with a result that shows it."))

    # length
    w = W["length"]
    words = len(re.findall(r"\w+", text))
    good_len = 300 <= words <= 1100
    checks.append(Check("Length", good_len,
                        w if good_len else _pts(w, words / 300 if words < 300 else 1 - (words - 1100) / 1100), w,
                        f"About {words} words." + (" A good length for one to two pages." if good_len else ""),
                        None if good_len else ("Too short: add projects, bullets or skills." if words < 300
                                               else "Too long: keep it to 1-2 pages.")))

    for c in checks:
        c.why = WHY.get(c.name, "")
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
            "checks": [dict(c.__dict__, lost=c.out_of - c.points) for c in r.checks]}
