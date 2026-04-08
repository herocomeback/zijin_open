"""add prompt snapshot refs to run traces

Revision ID: 8fa76b8d3c67
Revises: 7b2c5d6e90ab
Create Date: 2025-12-05 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = '8fa76b8d3c67'
down_revision = '7b2c5d6e90ab'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'run_traces',
        sa.Column('prompt_snapshot_refs', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade():
    op.drop_column('run_traces', 'prompt_snapshot_refs')
