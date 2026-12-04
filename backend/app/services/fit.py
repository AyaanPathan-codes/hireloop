"""Fit label for one user and one job (CLAUDE.md core rule 4).

Compares the job's required years with the user's years, and the share of required skills
the user has. Skill matching here is by normalized name; step 5 adds similarity and the LLM.
"""
from dataclasses import dataclass, field

GOOD, STRETCH, NOT_YET = "Good fit", "Stretch: worth applying", "Not for you yet"


@dataclass
class Fit:
    label: str
    reasons: list[str] = field(default_factory=list)
    have: list[str] = field(default_factory=list)      # required skills the user has
    missing: list[str] = field(default_factory=list)   # required skills the user doesn't list


def compute(user_years: float | None, user_skill_keys: set[str], job_min: float | None,
            required: list[list[tuple[str, str]]]) -> Fit:
    """`required` is one list per requirement of [(normalized_name, display_name)]; a list with
    several entries is a set of alternatives ("Java or Go") and any one of them meets it."""
    years = float(user_years or 0)
    have, missing = [], []
    for group in required:
        owned = [name for key, name in group if key in user_skill_keys]
        if owned:
            have.extend(owned)
        else:
            missing.append(" or ".join(name for _, name in group))
    met = len(required) - len(missing)
    share = met / len(required) if required else None
    gap = float(job_min) - years if job_min is not None else 0.0

    reasons = []
    if job_min is not None:
        reasons.append(f"Asks for {float(job_min):g}+ years; you have {years:g}.")
    if required:
        reasons.append(f"You have {met} of {len(required)} required skills.")

    if gap <= 0.5 and (share is None or share >= 0.6):
        label = GOOD
    elif gap <= 2 and (share is None or share >= 0.3):
        label = STRETCH
    else:
        label = NOT_YET
    return Fit(label, reasons, have, missing)
