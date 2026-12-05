"""Referral message (CLAUDE.md section 8.5): a short draft asking someone at the company for a referral.

Free (no credits), not stored. The AI only gets facts from the profile, and code checks its draft the way
tailoring does (core rule 2): no number that isn't in those facts, no job skill the user doesn't have, within the
channel's length. Anything else, or the AI being busy, gives a plain template built from the same facts.
"""
import json
import logging
import re

from pydantic import BaseModel

from app.models import Job, User
from app.schemas.application import ReferralIn, ReferralOut
from app.schemas.profile import ProfileOut
from app.services import llm, matching
from app.services.profile import get_profile
from app.services.tailoring import _forms

log = logging.getLogger("hireloop.referral")

LIMITS = {"linkedin_note": ("chars", 300), "message": ("words", 80), "email": ("words", 80)}


class ReferralDraft(BaseModel):
    message: str = ""
    subject: str | None = None


def _first(name: str | None) -> str:
    return (name or "").strip().split(" ")[0] if name and name.strip() else ""


def facts(p: ProfileOut, job: Job) -> dict:
    """What the AI may use: the user's skills that the job asks for, and their strongest lines."""
    job_skills = [js.skill.name for js in job.skills]
    have_forms = set().union(*(_forms(s) for s in p.skills)) if p.skills else set()
    implied = set().union(*(matching.implied(matching.key(s)) for s in p.skills)) if p.skills else set()
    matched = [j for j in job_skills if _forms(j) & have_forms or matching.key(j) in implied][:6]
    highlights = []
    for x in p.experiences[:2]:
        highlights.append(f"{x.role} at {x.company}")
        highlights += [b.text for b in sorted(x.bullets, key=lambda b: -b.priority)[:1]]
    for pr in p.projects[:2]:
        highlights.append(f"Project {pr.name}: " + (pr.bullets[0].text if pr.bullets else (pr.description or "")))
    college = p.education[0].institution if p.education else None
    return {"name": p.full_name or "", "headline": p.headline, "college": college,
            "skills": matched or p.skills[:5], "highlights": [h[:220] for h in highlights if h][:5]}


def _fits(text: str, channel: str) -> bool:
    kind, n = LIMITS[channel]
    return len(text) <= n if kind == "chars" else len(text.split()) <= n


def _honest(draft: str, me: dict, job: Job, p: ProfileOut, to_name: str | None) -> bool:
    allowed_text = " ".join([json.dumps(me), job.title or "", job.company or "", to_name or ""])
    if not set(re.findall(r"\d+(?:\.\d+)?", draft)) <= set(re.findall(r"\d+(?:\.\d+)?", allowed_text)):
        return False
    have_forms = set().union(*(_forms(s) for s in p.skills)) if p.skills else set()
    implied = set().union(*(matching.implied(matching.key(s)) for s in p.skills)) if p.skills else set()
    foreign = {matching.key(j.skill.name) for j in job.skills
               if not (_forms(j.skill.name) & have_forms) and matching.key(j.skill.name) not in implied}
    if matching._ngrams(draft) & foreign:
        return False
    return "[" not in draft  # no "[Name]" placeholders


def template(me: dict, job: Job, data: ReferralIn) -> ReferralDraft:
    hi = f"Hi {_first(data.recipient_name)}," if data.recipient_name else "Hi,"
    who = me.get("headline") or (f"a student at {me['college']}" if me.get("college") else "a fresher")
    if data.relation == "alumni" and me.get("college"):
        who += f", also from {me['college']}"
    skills = ", ".join(me["skills"][:3])
    ask = "Could you consider me for it?" if data.relation == "recruiter" else "Would you be open to referring me?"
    body = (f"{hi} I'm {me['name'] or 'reaching out'}, {who}. I'm applying for the {job.title} role at "
            f"{job.company}" + (f" and have worked with {skills}" if skills else "") + f". {ask} "
            f"Happy to share my resume. Thanks, {_first(me['name'])}".rstrip(", "))
    if data.channel == "linkedin_note" and len(body) > 300:
        body = f"{hi} I'm applying for the {job.title} role at {job.company}. {ask} Thanks, {_first(me['name'])}"
    subject = f"Referral for {job.title} at {job.company}"[:80] if data.channel == "email" else None
    return ReferralDraft(message=body.strip(), subject=subject)


def draft(db, user: User, job: Job, data: ReferralIn) -> ReferralOut:
    p = get_profile(db, user)
    me = facts(p, job)
    limit = "300 characters" if data.channel == "linkedin_note" else "80 words"
    payload = {"job": {"title": job.title, "company": job.company},
               "me": me, "to": {"name": data.recipient_name, "relation": data.relation}, "channel": data.channel}
    try:
        out = llm.generate("referral_message", ReferralDraft, json.dumps(payload, ensure_ascii=False))
        msg = (out.message or "").strip()
        if msg and _fits(msg, data.channel) and _honest(msg, me, job, p, data.recipient_name):
            subject = (out.subject or "").strip()[:120] or None if data.channel == "email" else None
            if data.channel == "email" and not subject:
                subject = f"Referral for {job.title} at {job.company}"[:80]
            return ReferralOut(message=msg, subject=subject, limit=limit, ai=True)
        log.info("referral draft rejected by checks for job %s", job.id)
    except llm.LLMError as e:
        log.warning("referral_message AI failed: %s", e)
    t = template(me, job, data)
    return ReferralOut(message=t.message, subject=t.subject, limit=limit, ai=False)
