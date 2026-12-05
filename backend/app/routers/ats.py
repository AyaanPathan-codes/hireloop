"""Standalone ATS check: paste or upload any resume, optionally a job description. Nothing is stored."""
from fastapi import APIRouter, Depends, Form, UploadFile

from app.core.errors import AppError
from app.core.security import CurrentUser, get_current_user
from app.schemas.job import ExtractedJob
from app.services import ats, llm
from app.services.resume_text import UnreadableResume, detect_kind, extract_text

router = APIRouter(prefix="/ats", tags=["ats"])
MAX_FILE = 5 * 1024 * 1024


@router.post("/check")
async def check(file: UploadFile | None = None, text: str = Form("", max_length=30_000),
                job_description: str = Form("", max_length=20_000),
                _: CurrentUser = Depends(get_current_user)):
    resume_text = text.strip()
    if file is not None and file.filename:
        data = await file.read(MAX_FILE + 1)
        kind = detect_kind(data, file.filename)
        if len(data) > MAX_FILE or kind is None:
            raise AppError("INVALID_UPLOAD", "Upload a PDF or DOCX file under 5 MB.", 400)
        try:
            resume_text = extract_text(data, kind)
        except UnreadableResume as e:
            raise AppError("INVALID_UPLOAD", str(e), 400)
    if len(resume_text) < 100:
        raise AppError("VALIDATION_ERROR", "Paste your resume text or upload the file.", 422)

    job, title = None, None
    jd = job_description.strip()
    if jd:
        if len(jd) < 50:
            raise AppError("VALIDATION_ERROR", "The job description is too short.", 422)
        try:
            extracted = llm.generate("extract_job", ExtractedJob, jd)
        except llm.LLMError:
            raise AppError("AI_BUSY", "We couldn't read the job description right now. Try again in a minute.", 503)
        title = extracted.title
        job = ats.JobTerms(required=[s.name for s in extracted.skills if s.importance == "required"],
                           nice=[s.name for s in extracted.skills if s.importance != "required"])
    return {**ats.to_dict(ats.score(resume_text, job)), "job_title": title, "with_job": job is not None}
