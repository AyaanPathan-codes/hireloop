"""Import every model here so Alembic and tests see the full metadata."""
from app.models.profile import (  # noqa: F401
    Education, Experience, ExperienceBullet, Profile, ProfileLink, Project, ProjectBullet,
)
from app.models.background_job import BackgroundJob  # noqa: F401
from app.models.resume import Resume  # noqa: F401
from app.models.user import User  # noqa: F401
