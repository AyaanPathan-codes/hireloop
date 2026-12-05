"""Fit label for one user and one job (CLAUDE.md core rule 4).

Compares the job's required years with the user's years, and the share of required skills
the user has. Which skills the user has is decided in services/matching.py (rules, then the LLM).
"""
from dataclasses import dataclass, field

GOOD, STRETCH, NOT_YET = "Good fit", "Stretch: worth applying", "Not for you yet"
UNKNOWN = "Not enough info"  # the post names no skills and no years: nothing to compare


@dataclass
class Fit:
    label: str
    reasons: list[str] = field(default_factory=list)
    have: list[str] = field(default_factory=list)      # required skills the profile shows
    missing: list[str] = field(default_factory=list)   # required skills with no evidence
    ask: list[str] = field(default_factory=list)       # related evidence: the user should confirm
    score: int | None = None  # match %: skills 80%, experience 20%; None when the post lists no skills


def compute(user_years: float | None, job_min: float | None, required: list[list[tuple[str, str]]]) -> Fit:
    """`required` is one list per requirement of [(display_name, status)], status have | ask | gap.
    A list with several entries is a set of alternatives ("Java or Go"): any one of them meets it.
    A requirement to confirm (`ask`) counts half."""
    if not required and (job_min is None or float(job_min) - float(user_years or 0) <= 2):
        reasons = [f"Asks for {float(job_min):g}+ years; you have {float(user_years or 0):g}."] if job_min is not None else []
        return Fit(UNKNOWN, reasons + ["The post doesn't list required skills, so we can't match it yet."])
    years = float(user_years or 0)
    have, missing, ask = [], [], []
    for group in required:
        owned = [name for name, status in group if status == "have"]
        maybe = [name for name, status in group if status == "ask"]
        if owned:
            have.extend(owned)
        elif maybe:
            ask.append(" or ".join(maybe))
        else:
            missing.append(" or ".join(name for name, _ in group))
    met = len(required) - len(missing) - len(ask)
    share = (met + 0.5 * len(ask)) / len(required) if required else None
    gap = float(job_min) - years if job_min is not None else 0.0

    reasons = []
    if job_min is not None:
        reasons.append(f"Asks for {float(job_min):g}+ years; you have {years:g}.")
    if required:
        line = f"You have {met} of {len(required)} required skills"
        reasons.append(line + (f"; {len(ask)} more to confirm." if ask else "."))

    if gap <= 0.5 and (share is None or share >= 0.6):
        label = GOOD
    elif gap <= 2 and (share is None or share >= 0.3):
        label = STRETCH
    else:
        label = NOT_YET
    return Fit(label, reasons, have, missing, ask, score(share, gap))


def score(share: float | None, years_short: float) -> int | None:
    """Match %: required skills count 80% (a skill to confirm counts half), experience 20%
    (full when the user has the years asked for, nothing when 3+ years short)."""
    if share is None:
        return None
    experience = 1.0 if years_short <= 0 else max(0.0, 1 - years_short / 3)
    return round(100 * (0.8 * share + 0.2 * experience))
