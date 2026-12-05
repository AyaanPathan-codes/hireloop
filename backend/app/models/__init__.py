"""Import every model here so Alembic and tests see the full metadata."""
from app.models.profile import (  # noqa: F401
    Achievement, Certification, Education, Experience, ExperienceBullet, Position, Profile, ProfileLink, Project, ProjectBullet,
)
from app.models.application import Application  # noqa: F401
from app.models.background_job import BackgroundJob  # noqa: F401
from app.models.job import Job, JobAnalysis, JobSkill  # noqa: F401
from app.models.resume import Resume  # noqa: F401
from app.models.skill import Skill, UserSkill  # noqa: F401
from app.models.tailored_resume import TailoredResume  # noqa: F401
from app.models.user import User  # noqa: F401
