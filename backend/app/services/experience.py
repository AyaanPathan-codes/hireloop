"""Fresher / experienced detection for job posts (CLAUDE.md core rule 3).

Rules first; the LLM's estimate is used only when these find nothing (`vague`).
"""
import re
from dataclasses import dataclass

YEARS = r"(?:years?|yrs?)"
RANGE = re.compile(rf"(\d{{1,2}}(?:\.\d)?)\s*\+?\s*(?:-|–|—|to)\s*(\d{{1,2}}(?:\.\d)?)\s*\+?\s*{YEARS}", re.I)
MIN_PLUS = re.compile(rf"(\d{{1,2}}(?:\.\d)?)\s*\+\s*{YEARS}", re.I)
MIN_WORDS = re.compile(rf"(?:minimum|min\.?|at\s*least|atleast)\s*(?:of\s*)?(\d{{1,2}}(?:\.\d)?)\s*{YEARS}", re.I)
PLAIN = re.compile(
    rf"(\d{{1,2}}(?:\.\d)?)\s*{YEARS}\s*(?:of\s*)?(?:relevant\s*|professional\s*|industry\s*|work\s*|hands[-\s]on\s*)?"
    r"(?:experience|exp\b)", re.I)
FRESHER = re.compile(
    r"\b(freshers?|entry[\s-]level|new[\s-]?grad(?:uate)?s?|graduate\s+trainee|campus\s+(?:hire|hiring|drive)|"
    r"no\s+(?:prior\s+)?experience\s+(?:is\s+)?required|0\s*years?)\b", re.I)
SENIOR_TITLE = re.compile(r"\b(senior|sr\.?|lead|principal|staff|architect|head|manager|director)\b", re.I)
ENTRY_TITLE = re.compile(r"\b(intern|internship|trainee|graduate|fresher|apprentice)\b", re.I)
JUNIOR_TITLE = re.compile(r"\b(junior|jr\.?|associate)\b", re.I)
MAX_YEARS = 30


@dataclass
class ExperienceInfo:
    min_years: float | None
    max_years: float | None
    label: str  # fresher | junior | mid | senior | unknown
    fit_warning: str | None
    vague: bool  # rules found nothing: caller may use the LLM's estimate


def level_for(min_years: float) -> str:
    if min_years < 1:
        return "fresher"
    if min_years < 3:
        return "junior"
    if min_years < 6:
        return "mid"
    return "senior"


def _num(s: str) -> float | None:
    v = float(s)
    return v if 0 <= v <= MAX_YEARS else None


def _years(text: str) -> tuple[float | None, float | None]:
    if m := RANGE.search(text):
        lo, hi = _num(m.group(1)), _num(m.group(2))
        if lo is not None and hi is not None and lo <= hi:
            return lo, hi
    for pattern in (MIN_PLUS, MIN_WORDS, PLAIN):
        if m := pattern.search(text):
            if (lo := _num(m.group(1))) is not None:
                return lo, None
    return None, None


def detect(title: str, description: str) -> ExperienceInfo:
    title = title or ""
    text = f"{title}\n{description or ''}"
    lo, hi = _years(text)
    says_fresher = bool(FRESHER.search(text)) or bool(ENTRY_TITLE.search(title))

    warning = None
    if says_fresher and lo is not None and lo >= 2:
        warning = f"Says it is for freshers but asks for {lo:g}+ years of experience."

    if lo is not None:
        label = "fresher" if says_fresher and lo <= 1 else level_for(lo)
        return ExperienceInfo(lo, hi, label, warning, vague=False)
    if says_fresher:
        return ExperienceInfo(0, 1, "fresher", None, vague=False)
    if SENIOR_TITLE.search(title):
        return ExperienceInfo(None, None, "senior", None, vague=False)
    if JUNIOR_TITLE.search(title):
        return ExperienceInfo(None, None, "junior", None, vague=False)
    return ExperienceInfo(None, None, "unknown", None, vague=True)


def from_estimate(min_years: float | None, max_years: float | None) -> ExperienceInfo:
    """LLM estimate for vague posts. Still labelled by the same thresholds."""
    if min_years is None or not 0 <= min_years <= MAX_YEARS:
        return ExperienceInfo(None, None, "unknown", None, vague=True)
    if max_years is not None and not min_years <= max_years <= MAX_YEARS:
        max_years = None
    return ExperienceInfo(min_years, max_years, level_for(min_years), None, vague=False)
