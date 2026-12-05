"""tailored_resumes.job_id nullable: general ATS resumes with no job

Revision ID: e7b2c9a4d1f8
Revises: c4e1a9d2b7f3
"""
from typing import Sequence, Union

from alembic import op

revision: str = "e7b2c9a4d1f8"
down_revision: Union[str, Sequence[str], None] = "c4e1a9d2b7f3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("tailored_resumes") as b:
        b.alter_column("job_id", nullable=True)


def downgrade() -> None:
    op.execute("DELETE FROM tailored_resumes WHERE job_id IS NULL")
    with op.batch_alter_table("tailored_resumes") as b:
        b.alter_column("job_id", nullable=False)
