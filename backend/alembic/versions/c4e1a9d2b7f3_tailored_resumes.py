"""tailored_resumes

Revision ID: c4e1a9d2b7f3
Revises: 77671a0b3bcc
Create Date: 2026-12-05
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = 'c4e1a9d2b7f3'
down_revision: Union[str, Sequence[str], None] = '77671a0b3bcc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'tailored_resumes',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('job_id', sa.Uuid(), nullable=False),
        sa.Column('template', sa.String(length=30), nullable=False),
        sa.Column('pages', sa.Integer(), nullable=False),
        sa.Column('layout_json', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'),
                  nullable=True),
        sa.Column('pdf_path', sa.String(length=300), nullable=True),
        sa.Column('tex_path', sa.String(length=300), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['job_id'], ['jobs.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_tailored_resumes_user_id', 'tailored_resumes', ['user_id'])
    op.create_index('ix_tailored_resumes_job_id', 'tailored_resumes', ['job_id'])
    if op.get_bind().dialect.name == 'postgresql':  # RLS as a second layer (security checklist)
        op.execute('ALTER TABLE "tailored_resumes" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    op.drop_index('ix_tailored_resumes_job_id', table_name='tailored_resumes')
    op.drop_index('ix_tailored_resumes_user_id', table_name='tailored_resumes')
    op.drop_table('tailored_resumes')
