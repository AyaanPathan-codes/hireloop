"""Profile API shapes. GET /profile returns ProfileData, PUT /profile takes ProfileData (full replace)."""
from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

Short = Annotated[str, Field(min_length=1, max_length=200)]
BulletText = Annotated[str, Field(min_length=1, max_length=500)]


class _In(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")


class Link(_In):
    label: Annotated[str, Field(min_length=1, max_length=60)]
    url: Annotated[str, Field(min_length=1, max_length=500)]

    @field_validator("url")
    @classmethod
    def safe_scheme(cls, v: str) -> str:
        # Core rule 10: only http(s) or mailto links.
        if not v.lower().startswith(("http://", "https://", "mailto:")):
            raise ValueError("Link must start with http://, https:// or mailto:")
        return v


class Bullet(_In):
    text: BulletText
    priority: int = Field(default=50, ge=0, le=100)


class EducationItem(_In):
    degree: Short
    institution: Short
    score: str | None = Field(default=None, max_length=40)  # CGPA or percentage, as written
    start_date: date | None = None
    end_date: date | None = None


class ExperienceItem(_In):
    role: Short
    company: Short
    location: str | None = Field(default=None, max_length=120)
    start_date: date | None = None
    end_date: date | None = None  # null = current
    bullets: list[Bullet] = Field(default_factory=list, max_length=15)


class ProjectItem(_In):
    name: Short
    description: str | None = Field(default=None, max_length=1000)
    bullets: list[Bullet] = Field(default_factory=list, max_length=15)
    links: list[Link] = Field(default_factory=list, max_length=5)


class CertificationItem(_In):
    name: Short
    issuer: str | None = Field(default=None, max_length=200)
    issued_on: date | None = None
    url: str | None = Field(default=None, max_length=500)

    @field_validator("url")
    @classmethod
    def safe_scheme(cls, v: str | None) -> str | None:
        if v and not v.lower().startswith(("http://", "https://")):
            raise ValueError("Link must start with http:// or https://")
        return v or None


class AchievementItem(_In):
    title: Annotated[str, Field(min_length=1, max_length=300)]
    description: str | None = Field(default=None, max_length=1000)
    achieved_on: date | None = None


class PositionItem(_In):
    role: Short
    organization: Short
    start_date: date | None = None
    end_date: date | None = None
    description: str | None = Field(default=None, max_length=1000)


SkillName = Annotated[str, Field(min_length=1, max_length=60)]
CourseName = Annotated[str, Field(min_length=1, max_length=100)]


class ProfileData(_In):
    full_name: str | None = Field(default=None, max_length=200)
    headline: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=30)
    location: str | None = Field(default=None, max_length=120)
    summary: str | None = Field(default=None, max_length=2000)
    years_experience: Decimal | None = Field(default=None, ge=0, le=60)
    country: str = Field(default="IN", min_length=2, max_length=2)
    links: list[Link] = Field(default_factory=list, max_length=10)  # header links
    education: list[EducationItem] = Field(default_factory=list, max_length=10)
    experiences: list[ExperienceItem] = Field(default_factory=list, max_length=20)
    projects: list[ProjectItem] = Field(default_factory=list, max_length=20)
    skills: list[SkillName] = Field(default_factory=list, max_length=100)
    certifications: list[CertificationItem] = Field(default_factory=list, max_length=20)
    achievements: list[AchievementItem] = Field(default_factory=list, max_length=20)
    positions: list[PositionItem] = Field(default_factory=list, max_length=10)
    coursework: list[CourseName] = Field(default_factory=list, max_length=30)


class ProfileOut(ProfileData):
    email: str | None = None
    experience_level: str | None = None  # computed on the server from years_experience


class MissingInfo(BaseModel):
    field: str
    message: str
    required: bool


class LinkCheckResult(BaseModel):
    url: str
    ok: bool
    status: int | None = None
    note: str | None = None


class LinkCheckJob(BaseModel):
    job_id: str
    status: str  # queued | running | done | failed
    links: list[LinkCheckResult] = []
