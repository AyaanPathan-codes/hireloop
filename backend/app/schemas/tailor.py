from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class TailorIn(BaseModel):
    job_id: str = Field(min_length=1, max_length=40)
    pages: Literal[1, 2] = 1
    template: Literal["classic"] = "classic"
    source: str | None = Field(default=None, max_length=60)  # "resume:<id>" or "upload:<id>"; None = profile


class SourceOut(BaseModel):
    id: str
    name: str
    created_at: datetime


class RebuildIn(BaseModel):
    pages: Literal[1, 2] | None = None
    restore: list[str] = Field(default_factory=list, max_length=50)  # original texts of cut bullets to put back


class CutBullet(BaseModel):
    entry: str
    text: str  # as it appeared on the resume
    original: str  # as in the profile; send this back in `restore`


class TailorOut(BaseModel):
    id: str
    job_id: str | None  # None: general ATS resume
    job_title: str | None = None
    company: str | None = None
    status: str  # building | ready | failed
    error: str | None = None
    pages_requested: int
    pages: int | None = None  # actual pages of the PDF
    fits: bool | None = None
    cut: list[CutBullet] = []
    pinned: list[str] = []
    warning: str | None = None
    tailored: bool | None = None  # false: the AI was unavailable, built from the profile as is
    rewritten: int = 0
    ats_before: dict | None = None  # your profile as it is, for this job
    ats_after: dict | None = None  # this tailored resume
    match_score: int | None = None  # the job's match % for you now
    source: str = "profile"  # profile | upload
    source_name: str | None = None  # uploaded file name
    changes: dict | None = None  # renamed / added skills, rewritten bullets
    created_at: datetime
    free_rebuild_until: datetime


class QuotaOut(BaseModel):
    used: int
    limit: int
    left: int


class LinkOut(BaseModel):
    url: str
