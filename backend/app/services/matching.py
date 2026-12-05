"""Does the user have the skills a job asks for? (CLAUDE.md section 8, step 3: job analysis)

Layer 1, rules (instant, free): normalized names and aliases ("OOPs" = "Object Oriented Programming"),
skills implied by more specific ones (PostgreSQL -> SQL), and evidence anywhere in the profile:
skills, coursework, certifications, project and experience text.
Layer 2, the LLM, only for skills the rules couldn't place; cached per user and job in job_analyses,
redone when the profile changes (profile_hash).

Statuses: have (the profile shows it) | ask (related, the user must confirm: core rule 1) | gap.
"""
import hashlib
import json
import re
from dataclasses import dataclass, field

from app.schemas.profile import ProfileOut
from app.services.llm import PROMPT_VERSIONS
from app.services.skills import IMPLIES, normalize

HAVE, ASK, GAP = "have", "ask", "gap"
WORD = re.compile(r"[A-Za-z0-9+#.]+(?:[-/][A-Za-z0-9+#.]+)*")
MAX_NGRAM = 5


def implied(k: str) -> set[str]:
    """Matching keys a skill implies (PostgreSQL -> SQL). IMPLIES is keyed by normalize(); key() may also
    drop a plural "s" ("Redis" -> "redi"), so both forms are looked up."""
    return {key(x) for x in _IMPLIES_BY_KEY.get(k, ())}


def key(name: str) -> str:
    """Matching key: normalized name, singular ("rest apis" and "REST API" are one key)."""
    k = normalize(name)
    return k[:-1] if len(k) > 4 and k.endswith("s") and not k.endswith("ss") else k


_IMPLIES_BY_KEY: dict[str, set[str]] = {}
for _src, _dst in IMPLIES.items():
    _IMPLIES_BY_KEY.setdefault(key(_src), set()).update(_dst)
    _IMPLIES_BY_KEY.setdefault(_src, set()).update(_dst)


@dataclass
class Evidence:
    via: str  # skills | confirmed | coursework | certification | project | experience | position | achievement | ai
    detail: str | None = None  # "Coursework: OOPs", "Project: Hireloop"

    def text(self) -> str:
        return self.detail or {"skills": "In your skills"}.get(self.via, self.via.capitalize())


@dataclass
class MatchProfile:
    evidence: dict[str, Evidence] = field(default_factory=dict)
    payload: dict = field(default_factory=dict)  # compact profile for the LLM
    digest: str = ""

    def find(self, skill_name: str) -> Evidence | None:
        return self.evidence.get(key(skill_name))


def _ngrams(text: str) -> set[str]:
    words = WORD.findall(text)
    out = set()
    for i in range(len(words)):
        for n in range(1, MAX_NGRAM + 1):
            if i + n <= len(words):
                k = key(" ".join(words[i:i + n]))
                if len(k) > 2:  # "go", "c", "r" in free text are too ambiguous
                    out.add(k)
    return out


def _clip(s: str | None, n: int = 300) -> str:
    return (s or "").strip()[:n]


def build_profile(p: ProfileOut, confirmed: dict[str, str] | None = None) -> MatchProfile:
    """`confirmed`: {matching key: where they used it} from the user's yes answers. They count as
    evidence but stay out of `payload`/`digest`, so answering a question doesn't redo every AI check."""
    m = MatchProfile()
    confirmed = confirmed or {}

    def add(k: str, ev: Evidence) -> None:
        if k and k not in m.evidence:
            m.evidence[k] = ev

    # Explicit lists first (strongest evidence), then free text.
    resume_skills = [s for s in p.skills if key(s) not in confirmed]
    for s in resume_skills:
        add(key(s), Evidence("skills", None))
    for k, where in confirmed.items():
        add(k, Evidence("confirmed", f"You confirmed: {where}" if where else "You confirmed it"))
    for c in p.coursework:
        add(key(c), Evidence("coursework", f"Coursework: {c}"))
    for c in p.certifications:
        add(key(c.name), Evidence("certification", f"Certification: {c.name}"))
        for k in _ngrams(c.name):
            add(k, Evidence("certification", f"Certification: {c.name}"))

    texts: list[tuple[str, str, str]] = []
    for pr in p.projects:
        texts.append(("project", f"Project: {pr.name}",
                      " \n".join([pr.name, pr.description or "", *[b.text for b in pr.bullets]])))
    for x in p.experiences:
        texts.append(("experience", f"{x.role} at {x.company}", " \n".join([x.role, *[b.text for b in x.bullets]])))
    for x in p.positions:
        texts.append(("position", f"{x.role}, {x.organization}", f"{x.role} \n{x.description or ''}"))
    for a in p.achievements:
        texts.append(("achievement", f"Achievement: {a.title}", f"{a.title} \n{a.description or ''}"))
    for via, label, text in texts:
        for k in _ngrams(text):
            add(k, Evidence(via, label))

    # A specific skill shows the general one: PostgreSQL -> SQL, Spring Boot -> Java.
    for k, ev in list(m.evidence.items()):
        for k2 in implied(k):
            add(k2, ev)

    m.payload = {
        "skills": resume_skills[:100],
        "coursework": p.coursework[:30],
        "certifications": [c.name for c in p.certifications][:20],
        "projects": [{"name": pr.name, "description": _clip(pr.description),
                      "bullets": [_clip(b.text) for b in pr.bullets[:6]]} for pr in p.projects[:10]],
        "experience": [{"role": x.role, "company": x.company, "bullets": [_clip(b.text) for b in x.bullets[:6]]}
                       for x in p.experiences[:10]],
        "positions": [{"role": x.role, "organization": x.organization, "description": _clip(x.description)}
                      for x in p.positions[:10]],
    }
    # The prompt version is part of the hash: a better prompt redoes old checks on the next open.
    m.digest = hashlib.sha256(json.dumps([m.payload, PROMPT_VERSIONS["match_skills"]], sort_keys=True).encode()).hexdigest()
    return m
