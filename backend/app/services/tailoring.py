"""Tailored resumes (build step 6): profile + job -> AI-ranked, reworded bullets -> resume_engine PDF.

Core rules enforced here, not only in the prompt:
- rule 2 (no invented experience): the AI's rewrite of a bullet is used only if it adds no number and no
  job skill that the user doesn't have (profile skills + confirmed user_skills). Otherwise the original stays.
  Entries, dates and links come from the profile, never from the AI. Skill rows only list the user's skills.
- rule 6 (free plan): FREE_TAILORS per calendar month, counted on the server under a row lock.
"""
import copy
import json
import logging
import re
import uuid
from datetime import date, datetime, timedelta, timezone

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import Job, TailoredResume, User
from app.schemas.profile import ProfileOut
from app.services import job_queue, llm, matching, storage
from app.services.jobs import _visible
from app.services.profile import get_profile
from app.services.resume_engine import engine

log = logging.getLogger("hireloop.tailoring")
REBUILD_FREE_HOURS = 24
PINNED = 1000  # priority for bullets the user put back: cut last
JD_CHARS = 6000


# ---- AI output ---------------------------------------------------------------------------------

class TailorBullet(BaseModel):
    id: str
    priority: int = Field(default=50, ge=0, le=100)
    text: str = ""


class TailorSkillGroup(BaseModel):
    label: str
    items: list[str] = []


class TailorResult(BaseModel):
    summary: str | None = None
    bullets: list[TailorBullet] = []
    skill_groups: list[TailorSkillGroup] = []


# ---- quota ---------------------------------------------------------------------------------------

def _month_start() -> datetime:
    return datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def used_this_month(db: Session, user_id: uuid.UUID) -> int:
    """Failed builds don't count: the user got nothing."""
    return db.scalar(select(func.count()).select_from(TailoredResume).where(
        TailoredResume.user_id == user_id, TailoredResume.created_at >= _month_start(),
        TailoredResume.status != "failed")) or 0


def quota(db: Session, user_id: uuid.UUID) -> dict:
    limit = get_settings().free_tailors_per_month
    used = used_this_month(db, user_id)
    return {"used": used, "limit": limit, "left": max(0, limit - used)}


# ---- profile -> engine format --------------------------------------------------------------------

def _month(d: date | None) -> str:
    return d.strftime("%b %Y") if d else ""


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text or ""))


def _plain(text: str) -> str:
    return (text or "").replace("**", "")


def source_bullets(p: ProfileOut) -> dict[str, tuple[str, str]]:
    """{bullet id: (entry name, original text)} for every experience and project bullet."""
    out = {}
    for i, x in enumerate(p.experiences):
        for j, b in enumerate(x.bullets):
            out[f"e{i}.{j}"] = (x.role, b.text)
    for i, pr in enumerate(p.projects):
        for j, b in enumerate(pr.bullets):
            out[f"p{i}.{j}"] = (pr.name, b.text)
    return out


def safe_rewrite(original: str, rewrite: str, foreign_skills: set[str]) -> str:
    """Core rule 2: keep the rewrite only if it adds no number and no skill the user doesn't have."""
    new = (rewrite or "").strip()
    if not new or len(new) > 400 or new.count("**") % 2:
        return original
    if not _numbers(_plain(new)) <= _numbers(original):
        return original
    added = matching._ngrams(_plain(new)) - matching._ngrams(original)
    if added & foreign_skills:
        return original
    return new


def engine_profile(p: ProfileOut, ai: TailorResult | None, pinned: set[str],
                   allowed_skills: list[str], foreign_skills: set[str]) -> tuple[dict, dict[str, str]]:
    """The resume_engine JSON for this profile, with the AI's priorities and rewrites applied safely.
    Returns (profile, {text on the resume: original text}) so cuts can be traced back."""
    by_id = {b.id: b for b in (ai.bullets if ai else [])}
    shown_to_original: dict[str, str] = {}

    def bullets(prefix: str, items) -> list[dict]:
        out = []
        for j, b in enumerate(items):
            hit = by_id.get(f"{prefix}.{j}")
            text = safe_rewrite(b.text, hit.text, foreign_skills) if hit else b.text
            prio = PINNED if b.text in pinned else (hit.priority if hit else b.priority)
            shown_to_original[text] = b.text
            out.append({"text": text, "priority": prio})
        return out

    links = [{"label": l.label, "url": l.url} for l in p.links]
    header = {"name": p.full_name or "", "headline": p.headline or "", "location": p.location or "",
              "phone": p.phone or "", "email": p.email or "", "links": links}

    summary = p.summary
    if summary and ai and ai.summary:
        summary = safe_rewrite(summary, ai.summary, foreign_skills)

    # Skill rows: the AI's grouping, filtered to the user's own skills; anything it left out goes last.
    own = {matching.key(s): s for s in allowed_skills}
    rows, placed = [], set()
    for g in (ai.skill_groups if ai else [])[:4]:
        items = []
        for name in g.items:
            k = matching.key(name)
            if k in own and k not in placed:
                items.append(own[k])
                placed.add(k)
        if items and g.label.strip():
            rows.append({"label": g.label.strip()[:40], "items": items})
    rest = [s for k, s in own.items() if k not in placed]
    if rest:
        rows.append({"label": "Other" if rows else "Skills", "items": rest})

    extras = [f"{c.name}" + (f" ({c.issuer})" if c.issuer else "") for c in p.certifications]
    extras += [a.title + (f": {a.description}" if a.description else "") for a in p.achievements]
    extras += [f"{x.role}, {x.organization}" + (f": {x.description}" if x.description else "") for x in p.positions]

    profile = {
        "header": header,
        "summary": summary or "",
        "skills": rows,
        "experience": [{"role": x.role, "company": x.company, "location": x.location or "",
                        "start": _month(x.start_date), "end": _month(x.end_date) or "Present",
                        "bullets": bullets(f"e{i}", x.bullets)} for i, x in enumerate(p.experiences)],
        "projects": [{"name": pr.name,
                      "tech": [pr.description] if pr.description and len(pr.description) <= 120 else [],
                      "links": [{"label": l.label, "url": l.url} for l in pr.links],
                      "bullets": bullets(f"p{i}", pr.bullets)} for i, pr in enumerate(p.projects)],
        "education": [{"degree": e.degree, "institution": e.institution, "score": e.score or "",
                       "end": _month(e.end_date)} for e in p.education],
        "achievements": extras,
        # India default (CLAUDE.md 13b): freshers lead with education; experienced people with experience.
        "section_order": (["summary", "education", "skills", "experience", "projects", "achievements"]
                          if (p.years_experience or 0) < 1 else
                          ["summary", "skills", "experience", "projects", "education", "achievements"]),
    }
    return profile, shown_to_original


def missing_required(p: ProfileOut) -> list[dict]:
    """Prompts that block building (name, email, phone, dates), from the engine's own check."""
    prof, _ = engine_profile(p, None, set(), p.skills, set())
    return [{"field": m.field, "message": m.message} for m in engine.find_missing_info(prof) if m.required]


# ---- requests ------------------------------------------------------------------------------------

def _get_job(db: Session, user: User, job_id: uuid.UUID) -> Job:
    job = db.scalar(_visible(user.id).where(Job.id == job_id))
    if job is None:
        raise AppError("NOT_FOUND", "Job not found.", 404)
    if job.analysis_status != "ready":
        raise AppError("JOB_NOT_READY", "We're still reading this job. Try again in a few seconds.", 409)
    return job


def _check_profile(db: Session, user: User) -> None:
    missing = missing_required(get_profile(db, user))
    if missing:
        raise AppError("PROFILE_INCOMPLETE", "Add the missing details to your profile first.", 422,
                       {"missing": missing})


def _take_quota(db: Session, user: User) -> None:
    """Core rule 6, on the server: lock the user row so two requests can't both take the last one."""
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    q = quota(db, user.id)
    if q["left"] <= 0:
        db.rollback()
        raise AppError("QUOTA_EXCEEDED",
                       f"You've used your {q['limit']} free tailored resumes this month. Credit packs are coming soon.",
                       402, q)


def create(db: Session, user: User, job_id: uuid.UUID, pages: int, template: str) -> TailoredResume:
    job = _get_job(db, user, job_id)
    _check_profile(db, user)
    _take_quota(db, user)
    tr = TailoredResume(user_id=user.id, job_id=job.id, pages=pages, template=template, status="building",
                        layout_json={"pinned": []})
    db.add(tr)
    db.flush()
    job_queue.enqueue(db, "build_resume", {"id": str(tr.id)}, user_id=user.id)
    db.commit()
    return tr


def get_own(db: Session, user: User, tr_id: uuid.UUID) -> TailoredResume:
    tr = db.scalar(select(TailoredResume).where(TailoredResume.id == tr_id, TailoredResume.user_id == user.id))
    if tr is None:
        raise AppError("NOT_FOUND", "Tailored resume not found.", 404)
    return tr


def free_until(tr: TailoredResume) -> datetime:
    created = tr.created_at if tr.created_at.tzinfo else tr.created_at.replace(tzinfo=timezone.utc)
    return created + timedelta(hours=REBUILD_FREE_HOURS)


def rebuild(db: Session, user: User, tr_id: uuid.UUID, pages: int | None, restore: list[str]) -> TailoredResume:
    """Same tailored resume within 24 hours: free. Later, a new one is started (counts against the quota)."""
    tr = get_own(db, user, tr_id)
    if tr.status == "building":
        raise AppError("BUSY", "This resume is still being built.", 409)
    layout = dict(tr.layout_json or {})
    cut = {c["original"] for c in layout.get("cut", [])}
    pinned = list(dict.fromkeys([*layout.get("pinned", []), *[t for t in restore if t in cut]]))
    if datetime.now(timezone.utc) >= free_until(tr):
        new = create(db, user, tr.job_id, pages or tr.pages, tr.template)
        new.layout_json = {"pinned": pinned}
        db.commit()
        return new
    _check_profile(db, user)
    tr.pages = pages or tr.pages
    tr.status, tr.error, tr.layout_json = "building", None, {**layout, "pinned": pinned}
    job_queue.enqueue(db, "build_resume", {"id": str(tr.id)}, user_id=user.id)
    db.commit()
    return tr


def list_own(db: Session, user: User, job_id: uuid.UUID | None) -> list[TailoredResume]:
    stmt = select(TailoredResume).where(TailoredResume.user_id == user.id)
    if job_id:
        stmt = stmt.where(TailoredResume.job_id == job_id)
    return list(db.scalars(stmt.order_by(TailoredResume.created_at.desc()).limit(50)))


def download_url(db: Session, user: User, tr_id: uuid.UUID, fmt: str, api_base: str, inline: bool) -> str:
    tr = get_own(db, user, tr_id)
    path = tr.pdf_path if fmt == "pdf" else tr.tex_path
    if tr.status != "ready" or not path:
        raise AppError("NOT_READY", "This resume isn't ready yet.", 409)
    job = db.get(Job, tr.job_id)
    name = "_".join(re.findall(r"[A-Za-z0-9]+", f"{user.full_name or 'Resume'} {job.company if job else ''}"))
    return storage.signed_url(path, f"{name or 'Resume'}_Resume.{fmt}", api_base, download=not inline)


# ---- worker --------------------------------------------------------------------------------------

def _ai_tailor(job: Job, p: ProfileOut, payload: dict) -> TailorResult | None:
    """None when the AI is unavailable on the last attempt: the resume is built from the profile as is."""
    ids = source_bullets(p)
    if not ids and not p.summary:
        return None
    text = {
        "job": {"title": job.title, "company": job.company, "description": (job.description or "")[:JD_CHARS],
                "skills": [js.skill.name for js in job.skills]},
        "resume": {"summary": p.summary, "skills": p.skills,
                   "bullets": [{"id": k, "entry": v[0], "text": v[1]} for k, v in ids.items()]},
    }
    try:
        return llm.generate("tailor_resume", TailorResult, json.dumps(text, ensure_ascii=False))
    except llm.LLMError as e:
        if e.retryable and not job_queue.is_last_attempt(payload):
            raise
        log.warning("tailor_resume AI failed for %s: %s", job.id, e)
        return None


def _latex_on_path() -> None:
    import os
    folder = get_settings().latex_bin_dir
    if folder and folder not in os.environ.get("PATH", "").split(os.pathsep):
        os.environ["PATH"] = folder + os.pathsep + os.environ.get("PATH", "")


def build_task(payload: dict, db: Session) -> dict:
    tr = db.get(TailoredResume, uuid.UUID(payload["id"]))
    if tr is None or tr.status != "building":
        return {"skipped": True}
    user, job = db.get(User, tr.user_id), db.get(Job, tr.job_id)
    if user is None or job is None:
        tr.status, tr.error = "failed", "The job was removed."
        db.commit()
        return {"status": "failed"}

    p = get_profile(db, user)
    ctx_allowed = p.skills  # profile skills, confirmed answers included; declined never
    have = {matching.key(s) for s in ctx_allowed}
    foreign = {matching.key(js.skill.name) for js in job.skills} - have
    for s in ctx_allowed:  # implied skills count as theirs too (PostgreSQL -> SQL)
        foreign -= {matching.key(x) for x in matching.IMPLIES.get(matching.key(s), ())}

    _latex_on_path()
    ai = _ai_tailor(job, p, payload)
    layout = dict(tr.layout_json or {})
    pinned = set(layout.get("pinned", []))
    prof, shown = engine_profile(p, ai, pinned, ctx_allowed, foreign)
    names = {**{b["text"]: x["role"] for x in prof["experience"] for b in x["bullets"]},
             **{b["text"]: x["name"] for x in prof["projects"] for b in x["bullets"]}}
    try:
        result = engine.build_resume(copy.deepcopy(prof), max_pages=tr.pages, template=tr.template)
    except (engine.CompileError, FileNotFoundError) as e:  # FileNotFoundError: pdflatex isn't installed
        log.warning("build_resume %s: LaTeX failed: %s", tr.id, (str(e).splitlines() or [""])[-1][:200])
        tr.status, tr.error = "failed", "We couldn't build the PDF. Try again, or contact us if it keeps failing."
        db.commit()
        return {"status": "failed"}

    cut = []
    for c in result.removed:  # "Entry name: bullet text" from the engine
        for text, entry in names.items():
            if c == f"{entry}: {text}":
                cut.append({"entry": entry, "text": text, "original": shown.get(text, text)})
                break
    base = f"{user.id}/tailored/{tr.id}"
    storage.save(f"{base}.pdf", result.pdf, "application/pdf")
    storage.save(f"{base}.tex", result.tex.encode("utf-8"), "application/x-tex")
    rewritten = sum(1 for t, o in shown.items() if t != o)
    tr.pdf_path, tr.tex_path, tr.status, tr.error = f"{base}.pdf", f"{base}.tex", "ready", None
    tr.layout_json = {**layout, "pinned": sorted(pinned), "cut": cut, "pages": result.pages, "fits": result.fits,
                      "warning": result.warning, "tailored": ai is not None, "rewritten": rewritten}
    db.commit()
    return {"status": "ready", "pages": result.pages, "cut": len(cut)}
