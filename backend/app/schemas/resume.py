"""Resume upload/parse shapes. ParsedResume is what the LLM must return (parse_resume prompt)."""
from pydantic import BaseModel, Field


class ParsedLink(BaseModel):
    label: str = ""
    url: str = ""


class ParsedEducation(BaseModel):
    degree: str = ""
    institution: str = ""
    score: str | None = None
    start_date: str | None = Field(default=None, description="YYYY-MM")
    end_date: str | None = Field(default=None, description="YYYY-MM or null")


class ParsedExperience(BaseModel):
    role: str = ""
    company: str = ""
    location: str | None = None
    start_date: str | None = Field(default=None, description="YYYY-MM")
    end_date: str | None = Field(default=None, description="YYYY-MM, null if current")
    bullets: list[str] = []


class ParsedProject(BaseModel):
    name: str = ""
    description: str | None = None
    bullets: list[str] = []
    links: list[ParsedLink] = []


class ParsedCertification(BaseModel):
    name: str = ""
    issuer: str | None = None
    issued_on: str | None = Field(default=None, description="YYYY-MM")
    url: str | None = None


class ParsedAchievement(BaseModel):
    title: str = ""
    description: str | None = None
    achieved_on: str | None = Field(default=None, description="YYYY-MM")


class ParsedPosition(BaseModel):
    role: str = ""
    organization: str = ""
    start_date: str | None = Field(default=None, description="YYYY-MM")
    end_date: str | None = Field(default=None, description="YYYY-MM, null if current")
    description: str | None = None


class ParsedResume(BaseModel):
    full_name: str | None = None
    headline: str | None = None
    phone: str | None = None
    location: str | None = None
    summary: str | None = None
    links: list[ParsedLink] = []
    education: list[ParsedEducation] = []
    experiences: list[ParsedExperience] = []
    projects: list[ParsedProject] = []
    skills: list[str] = []
    certifications: list[ParsedCertification] = []
    achievements: list[ParsedAchievement] = []
    positions: list[ParsedPosition] = []
    coursework: list[str] = []


class ResumeOut(BaseModel):
    id: str
    status: str  # parsing | ready | failed
    filename: str | None = None
    error: str | None = None
    parsed: ParsedResume | None = None
