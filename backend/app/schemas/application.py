from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Status = Literal["saved", "applied", "interview", "offer", "rejected"]


class ApplicationIn(BaseModel):
    """A job from GetTailrd (job_id), or one typed in by hand (company + title, optional link)."""
    model_config = ConfigDict(str_strip_whitespace=True)

    job_id: str | None = Field(default=None, max_length=40)
    company: str | None = Field(default=None, max_length=200)
    title: str | None = Field(default=None, max_length=300)
    job_url: str | None = Field(default=None, max_length=1000)
    status: Status = "saved"
    notes: str | None = Field(default=None, max_length=5000)
    tailored_resume_id: str | None = Field(default=None, max_length=40)


class ApplicationPatch(BaseModel):
    """Only the fields sent are changed; send null to clear follow_up_at, applied_at, notes, job_url or the resume."""
    model_config = ConfigDict(str_strip_whitespace=True)

    status: Status | None = None
    company: str | None = Field(default=None, min_length=1, max_length=200)
    title: str | None = Field(default=None, min_length=1, max_length=300)
    job_url: str | None = Field(default=None, max_length=1000)
    notes: str | None = Field(default=None, max_length=5000)
    applied_at: datetime | None = None
    follow_up_at: datetime | None = None
    tailored_resume_id: str | None = Field(default=None, max_length=40)


class MarkAppliedIn(BaseModel):
    tailored_resume_id: str | None = Field(default=None, max_length=40)


class ApplicationOut(BaseModel):
    id: str
    job_id: str | None
    company: str
    title: str
    location: str | None = None
    job_url: str | None = None  # the job's own link, or the one typed in
    status: Status
    applied_at: datetime | None
    follow_up_at: datetime | None
    follow_up_due: bool  # follow-up date reached, still waiting (applied or interview)
    notes: str | None
    tailored_resume_id: str | None
    created_at: datetime
    updated_at: datetime | None


class ReferralIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    recipient_name: str | None = Field(default=None, max_length=100)
    relation: Literal["alumni", "friend", "colleague", "recruiter", "stranger"] = "stranger"
    channel: Literal["linkedin_note", "message", "email"] = "message"


class ReferralOut(BaseModel):
    subject: str | None = None  # email only
    message: str
    limit: str  # what it was kept to, e.g. "300 characters" or "80 words"
    ai: bool  # False: the AI was busy, so this is a plain template
