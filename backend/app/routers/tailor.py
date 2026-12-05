import uuid

from fastapi import APIRouter, Depends, Form, Query, Request, UploadFile
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import CurrentUser, get_current_user
from app.models import Job, TailoredResume
from app.schemas.job import ManualJobIn
from app.schemas.tailor import LinkOut, QuotaOut, RebuildIn, SourceOut, TailorIn, TailorOut
from app.services import jobs as jobs_svc
from app.services import tailoring as svc
from app.services.profile import ensure_user

router = APIRouter(prefix="/tailor", tags=["tailoring"])


def _out(db: Session, tr: TailoredResume, user=None) -> TailorOut:
    job = db.get(Job, tr.job_id) if tr.job_id else None
    lj = tr.layout_json or {}
    return TailorOut(
        id=str(tr.id), job_id=str(tr.job_id) if tr.job_id else None, job_title=job.title if job else None,
        company=job.company if job else None, status=tr.status, error=tr.error, pages_requested=tr.pages,
        pages=lj.get("pages"), fits=lj.get("fits"), cut=lj.get("cut", []), pinned=lj.get("pinned", []),
        warning=lj.get("warning"), tailored=lj.get("tailored"), rewritten=lj.get("rewritten", 0),
        ats_before=lj.get("ats_before"), ats_after=lj.get("ats_after"),
        match_score=jobs_svc.match_score(db, user, job) if user is not None and job is not None else None,
        source=lj.get("source", "profile"), source_name=lj.get("filename"), changes=lj.get("changes"),
        created_at=tr.created_at, free_rebuild_until=svc.free_until(tr),
    )


def _uuid(value: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError:
        raise AppError("NOT_FOUND", "Not found.", 404)


@router.post("", response_model=TailorOut, status_code=201)
def start(data: TailorIn, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    u = ensure_user(db, user.id, user.email)
    return _out(db, svc.create(db, u, _uuid(data.job_id), data.pages, data.template, data.source))


@router.post("/upload", response_model=TailorOut, status_code=201)
async def start_from_upload(file: UploadFile, job_id: str = Form(max_length=40), pages: int = Form(1, ge=1, le=2),
                            user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """Tailor an uploaded PDF/DOCX for one job, without changing the profile."""
    data = await file.read(5 * 1024 * 1024 + 1)
    u = ensure_user(db, user.id, user.email)
    return _out(db, svc.create_from_upload(db, u, _uuid(job_id), pages, data, file.filename or ""))


@router.post("/quick", response_model=TailorOut, status_code=201)
async def quick(job_description: str = Form("", max_length=20_000), job_title: str = Form("", max_length=300),
                company: str = Form("", max_length=200), source: str = Form("", max_length=60),
                pages: int = Form(1, ge=1, le=2), file: UploadFile | None = None,
                user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """ATS resume in one step: a pasted job description (saved to the user's jobs) or none for a general
    ATS-friendly resume, from the profile, a saved resume (source) or a new file."""
    u = ensure_user(db, user.id, user.email)
    upload = None
    if file is not None and file.filename:
        upload = (await file.read(5 * 1024 * 1024 + 1), file.filename)
    job_id = None
    jd = job_description.strip()
    if jd:
        if len(jd) < 50:
            raise AppError("VALIDATION_ERROR", "The job description is too short. Paste all of it.", 422)
        job = jobs_svc.create_manual(db, u, ManualJobIn(description=jd, title=job_title.strip() or None,
                                                         company=company.strip() or None))
        job_id = job.id
    tr = svc.create(db, u, job_id, pages, source=source.strip() or None, upload=upload, allow_pending=True)
    return _out(db, tr, u)


@router.delete("/{tr_id}", status_code=204)
def remove(tr_id: str, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """Delete a generated resume (not the uploaded file it came from)."""
    svc.delete(db, ensure_user(db, user.id, user.email), _uuid(tr_id))


@router.get("/sources", response_model=list[SourceOut])
def sources(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """Resumes to tailor from besides the profile: imported files and earlier uploads."""
    return svc.sources(db, ensure_user(db, user.id, user.email))


@router.get("/quota", response_model=QuotaOut)
def quota(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.quota(db, ensure_user(db, user.id, user.email).id)


@router.get("", response_model=list[TailorOut])
def list_mine(job_id: str | None = Query(default=None, max_length=40),
              user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    u = ensure_user(db, user.id, user.email)
    return [_out(db, tr) for tr in svc.list_own(db, u, _uuid(job_id) if job_id else None)]


@router.get("/{tr_id}", response_model=TailorOut)
def get_one(tr_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    u = ensure_user(db, user.id, user.email)
    return _out(db, svc.get_own(db, u, tr_id), u)


@router.post("/{tr_id}/rebuild", response_model=TailorOut)
def rebuild(tr_id: uuid.UUID, data: RebuildIn, user: CurrentUser = Depends(get_current_user),
            db: Session = Depends(get_db)):
    u = ensure_user(db, user.id, user.email)
    return _out(db, svc.rebuild(db, u, tr_id, data.pages, data.restore))


@router.get("/{tr_id}/download", response_model=LinkOut)
def download(tr_id: uuid.UUID, request: Request, format: str = Query(default="pdf", pattern="^(pdf|tex)$"),
             inline: bool = False, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """A link that works for 10 minutes (core rule 12)."""
    u = ensure_user(db, user.id, user.email)
    api_base = str(request.base_url).rstrip("/") + "/api/v1"
    return LinkOut(url=svc.download_url(db, u, tr_id, format, api_base, inline))
