"""tailored_resumes.deleted_at: the user deleted it (kept as a marker so the monthly free count stays right)

Revision ID: a9c4e2f7b3d1
Revises: f3a8d6e1c2b9
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a9c4e2f7b3d1"
down_revision: Union[str, Sequence[str], None] = "f3a8d6e1c2b9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tailored_resumes", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("tailored_resumes", "deleted_at")
