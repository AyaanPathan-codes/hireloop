from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ---- LLM output (extract_job prompt) ----
class ExtractedSkill(BaseModel):
    name: str = ""
    importance: str = "required"  # required | nice_to_have
    alternatives: list[str] = []  # other skills accepted instead ("Java or Go")


class ExtractedJob(BaseModel):
    title: str | None = None
    company: str | None = None
    location: str | None = None
    skills: list[ExtractedSkill] = []
    experience_min_years: float | None = None
    experience_max_years: float | None = None


class SkillVerdict(BaseModel):
    skill: str = ""
    status: str = "gap"  # have | ask | gap
    evidence: str | None = None


class SkillMatchResult(BaseModel):
    results: list[SkillVerdict] = []


# ---- API ----
class ManualJobIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    description: Annotated[str, Field(min_length=50, max_length=20_000)]
    title: str | None = Field(default=None, max_length=300)
    company: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    source_url: str | None = Field(default=None, max_length=1000)

    @field_validator("source_url")
    @classmethod
    def safe_url(cls, v: str | None) -> str | None:
        if v and not v.lower().startswith(("http://", "https://")):
            raise ValueError("Link must start with http:// or https://")
        return v or None


class JobBasicsIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str | None = Field(default=None, max_length=300)
    company: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=200)


class JobUrlIn(BaseModel):
    url: Annotated[str, Field(min_length=8, max_length=1000)]


class FitOut(BaseModel):
    label: str
    score: int | None = None  # match %, 0-100; null when the post lists no skills
    reasons: list[str]
    have: list[str]
    missing: list[str]
    ask: list[str] = []  # related skills the user may have: to confirm (step 5)
    matching: str = "rules"  # rules | checking (AI running) | ai | ai_failed


class JobSkillOut(BaseModel):
    name: str
    importance: str
    have: bool
    status: str = "gap"  # have | ask | gap | checking
    evidence: str | None = None  # where the profile shows it: "Coursework: OOPs", "Project: Hireloop"
    alt_group: int | None = None  # skills with the same group are alternatives


class JobSummary(BaseModel):
    id: str
    source: str
    title: str | None
    company: str | None
    location: str | None
    experience_label: str
    experience_min_years: Decimal | None
    experience_max_years: Decimal | None
    fit_warning: str | None
    analysis_status: str
    fit: FitOut | None  # null until skills are extracted
    created_at: datetime
    posted_at: datetime | None = None


class JobDetail(JobSummary):
    description: str
    editable: bool = False  # added by this user, so title/company/city can be fixed
    closed: bool = False  # no longer listed by its source
    ats: dict | None = None  # ATS score of the user's profile for this job (services/ats.py)
    recommended_pages: int = 1  # resume length to suggest for this job (tailoring.recommended_pages)
    pages_reason: str = ""
    source_url: str | None
    skills: list[JobSkillOut]


class JobPage(BaseModel):
    items: list[JobSummary]
    page: int
    has_more: bool
    total: int = 0  # jobs matching the filters
    pages: int = 1
