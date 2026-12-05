"""tailored_resumes.files_until: generated PDF/.tex are a short-lived cache, rebuilt from layout_json

Revision ID: f3a8d6e1c2b9
Revises: e7b2c9a4d1f8
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f3a8d6e1c2b9"
down_revision: Union[str, Sequence[str], None] = "e7b2c9a4d1f8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tailored_resumes", sa.Column("files_until", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_tailored_resumes_files_until", "tailored_resumes", ["files_until"])


def downgrade() -> None:
    op.drop_index("ix_tailored_resumes_files_until", "tailored_resumes")
    op.drop_column("tailored_resumes", "files_until")
