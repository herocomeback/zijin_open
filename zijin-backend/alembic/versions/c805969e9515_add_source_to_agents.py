"""add source to agents

Revision ID: c805969e9515
Revises: 3c1a0e86c9e2
Create Date: 2025-11-25 19:08:50.123456

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c805969e9515'
down_revision = '3c1a0e86c9e2'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('agents', sa.Column('source', sa.String(length=50), server_default='internal', nullable=False))


def downgrade() -> None:
    op.drop_column('agents', 'source')

