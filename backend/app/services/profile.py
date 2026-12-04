"""Profile business logic. No FastAPI imports here (CLAUDE.md section 4)."""
import uuid
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    Achievement, Certification, Education, Experience, ExperienceBullet, Position, Profile, ProfileLink,
    Project, ProjectBullet, Skill, User, UserSkill,
)
from app.services.skills import clean_list, normalize
from app.schemas.profile import MissingInfo, ProfileData, ProfileOut


def ensure_user(db: Session, user_id: str, email: str | None) -> User:
    """Create the users row on first contact; keep email in sync with Supabase."""
    uid = uuid.UUID(user_id)
    user = db.get(User, uid)
    if user is None:
        user = User(id=uid, email=email)
        db.add(user)
        db.commit()
    elif email and user.email != email:
        user.email = email
        db.commit()
    return user


def experience_level(years: Decimal | None) -> str | None:
    """Server-side label from years of experience (never trusted from the client)."""
    if years is None:
        return None
    if years < 1:
        return "fresher"
    if years < 3:
        return "junior"
    if years < 6:
        return "mid"
    return "senior"


def _bullets(items, model, **fk):
    return [model(text=b.text, priority=b.priority, sort_order=i, **fk) for i, b in enumerate(items)]


def get_or_create_skills(db: Session, names: list[str]) -> list[Skill]:
    names = clean_list(names)
    keys = [normalize(n) for n in names]
    existing = {s.normalized_name: s for s in db.scalars(select(Skill).where(Skill.normalized_name.in_(keys)))}
    out = []
    for name, key in zip(names, keys):
        skill = existing.get(key)
        if skill is None:
            skill = Skill(name=name, normalized_name=key)
            db.add(skill)
            existing[key] = skill
        out.append(skill)
    db.flush()
    return out


def profile_skill_names(db: Session, user_id) -> list[str]:
    """Skills the user has: on their resume/profile or confirmed for a job (never declined ones)."""
    rows = db.scalars(select(UserSkill).where(UserSkill.user_id == user_id,
                                              UserSkill.source.in_(("resume", "confirmed"))))
    return sorted((r.skill.name for r in rows), key=str.lower)


def sync_profile_skills(db: Session, user_id, names: list[str]) -> None:
    """The profile's skill list is the truth for source=resume. Confirmed skills stay unless removed
    from the list; a declined skill the user now adds themselves becomes a profile skill."""
    wanted = {s.id: s for s in get_or_create_skills(db, names)}
    current = {us.skill_id: us for us in db.scalars(select(UserSkill).where(UserSkill.user_id == user_id))}
    for skill_id, us in current.items():
        if skill_id not in wanted and us.source in ("resume", "confirmed"):
            db.delete(us)
    for skill_id in wanted:
        us = current.get(skill_id)
        if us is None:
            db.add(UserSkill(user_id=user_id, skill_id=skill_id, source="resume"))
        elif us.source == "declined":
            us.source = "resume"


def get_profile(db: Session, user: User) -> ProfileOut:
    uid = user.id
    p = db.get(Profile, uid)
    edu = db.scalars(select(Education).where(Education.user_id == uid).order_by(Education.sort_order))
    exps = db.scalars(select(Experience).where(Experience.user_id == uid).order_by(Experience.sort_order))
    projs = db.scalars(select(Project).where(Project.user_id == uid).order_by(Project.sort_order))
    certs = db.scalars(select(Certification).where(Certification.user_id == uid).order_by(Certification.sort_order))
    achs = db.scalars(select(Achievement).where(Achievement.user_id == uid).order_by(Achievement.sort_order))
    poss = db.scalars(select(Position).where(Position.user_id == uid).order_by(Position.sort_order))
    header_links = db.scalars(
        select(ProfileLink)
        .where(ProfileLink.user_id == uid, ProfileLink.project_id.is_(None))
        .order_by(ProfileLink.created_at)
    )

    def link(l):
        return {"label": l.label, "url": l.url}

    def bullet(b):
        return {"text": b.text, "priority": b.priority}

    return ProfileOut(
        email=user.email,
        full_name=user.full_name,
        headline=p.headline if p else None,
        phone=p.phone if p else None,
        location=p.location if p else None,
        summary=p.summary if p else None,
        years_experience=p.years_experience if p else None,
        experience_level=p.experience_level if p else None,
        country=p.country if p else "IN",
        links=[link(l) for l in header_links],
        education=[
            {"degree": e.degree, "institution": e.institution, "score": e.score,
             "start_date": e.start_date, "end_date": e.end_date}
            for e in edu
        ],
        experiences=[
            {"role": e.role, "company": e.company, "location": e.location,
             "start_date": e.start_date, "end_date": e.end_date,
             "bullets": [bullet(b) for b in e.bullets]}
            for e in exps
        ],
        projects=[
            {"name": pr.name, "description": pr.description,
             "bullets": [bullet(b) for b in pr.bullets], "links": [link(l) for l in pr.links]}
            for pr in projs
        ],
        skills=profile_skill_names(db, uid),
        certifications=[
            {"name": c.name, "issuer": c.issuer, "issued_on": c.issued_on, "url": c.url} for c in certs
        ],
        achievements=[
            {"title": a.title, "description": a.description, "achieved_on": a.achieved_on} for a in achs
        ],
        positions=[
            {"role": x.role, "organization": x.organization, "start_date": x.start_date,
             "end_date": x.end_date, "description": x.description}
            for x in poss
        ],
        coursework=(p.coursework or []) if p else [],
    )


def replace_profile(db: Session, user: User, data: ProfileData) -> ProfileOut:
    """Full replace in one transaction: the form always sends the whole profile."""
    uid = user.id
    user.full_name = data.full_name

    p = db.get(Profile, uid) or Profile(user_id=uid)
    p.headline, p.phone, p.location, p.summary = data.headline, data.phone, data.location, data.summary
    p.years_experience = data.years_experience
    p.experience_level = experience_level(data.years_experience)
    p.country = data.country.upper()
    p.coursework = list(dict.fromkeys(c.strip() for c in data.coursework if c.strip())) or None
    db.add(p)

    # Delete children first (bullets, project links), then parents.
    exp_ids = select(Experience.id).where(Experience.user_id == uid)
    proj_ids = select(Project.id).where(Project.user_id == uid)
    db.execute(delete(ExperienceBullet).where(ExperienceBullet.experience_id.in_(exp_ids)))
    db.execute(delete(ProjectBullet).where(ProjectBullet.project_id.in_(proj_ids)))
    db.execute(delete(ProfileLink).where(ProfileLink.user_id == uid))
    for model in (Education, Experience, Project, Certification, Achievement, Position):
        db.execute(delete(model).where(model.user_id == uid))

    for l in data.links:
        db.add(ProfileLink(user_id=uid, label=l.label, url=l.url))
    for i, e in enumerate(data.education):
        db.add(Education(user_id=uid, sort_order=i, **e.model_dump()))
    for i, e in enumerate(data.experiences):
        exp = Experience(user_id=uid, sort_order=i, **e.model_dump(exclude={"bullets"}))
        exp.bullets = _bullets(e.bullets, ExperienceBullet)
        db.add(exp)
    for i, pr in enumerate(data.projects):
        proj = Project(user_id=uid, name=pr.name, description=pr.description, sort_order=i)
        proj.bullets = _bullets(pr.bullets, ProjectBullet)
        proj.links = [ProfileLink(user_id=uid, label=l.label, url=l.url) for l in pr.links]
        db.add(proj)

    for i, c in enumerate(data.certifications):
        db.add(Certification(user_id=uid, sort_order=i, **c.model_dump()))
    for i, a in enumerate(data.achievements):
        db.add(Achievement(user_id=uid, sort_order=i, **a.model_dump()))
    for i, x in enumerate(data.positions):
        db.add(Position(user_id=uid, sort_order=i, **x.model_dump()))
    sync_profile_skills(db, uid, data.skills)

    db.commit()
    db.expire_all()
    return get_profile(db, user)


def missing_info(profile: ProfileOut) -> list[MissingInfo]:
    """Prompts shown on the dashboard. `required` ones block a good tailored resume."""
    out: list[MissingInfo] = []

    def add(field, message, required):
        out.append(MissingInfo(field=field, message=message, required=required))

    if not profile.full_name:
        add("full_name", "Add your full name.", True)
    if not profile.phone:
        add("phone", "Add a phone number so recruiters can call you.", True)
    if profile.years_experience is None:
        add("years_experience", "Add your years of experience (0 if you are a fresher).", True)
    if not profile.education:
        add("education", "Add your college or degree.", True)
    if not profile.experiences and not profile.projects:
        add("projects", "Add at least one project or internship.", True)
    if len(profile.skills) < 3:
        add("skills", "Add your skills (languages, frameworks, tools) so we can match you to jobs.", True)
    if not profile.location:
        add("location", "Add your city.", False)
    labels = {l.label.lower() for l in profile.links}
    if "linkedin" not in labels:
        add("links", "Add your LinkedIn profile.", False)
    if "github" not in labels:
        add("links", "Add your GitHub profile.", False)
    for i, e in enumerate(profile.experiences):
        if len(e.bullets) < 2:
            add(f"experiences[{i}].bullets", f"Add at least 2 points for {e.role} at {e.company}.", False)
    for i, p in enumerate(profile.projects):
        if not p.bullets:
            add(f"projects[{i}].bullets", f"Add what you built in {p.name}.", False)
    return out


def all_link_urls(profile: ProfileOut) -> list[str]:
    urls = [l.url for l in profile.links]
    for p in profile.projects:
        urls += [l.url for l in p.links]
    return urls
