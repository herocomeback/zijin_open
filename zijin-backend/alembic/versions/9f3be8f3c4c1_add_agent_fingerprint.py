"""add fingerprint column to agents

Revision ID: 9f3be8f3c4c1
Revises: 8fa76b8d3c67
Create Date: 2025-12-06 12:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "9f3be8f3c4c1"
down_revision = "8fa76b8d3c67"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "agents",
        sa.Column("fingerprint", sa.String(length=128), nullable=True),
    )
    op.create_index("idx_agents_fingerprint", "agents", ["fingerprint"])


def downgrade():
    op.drop_index("idx_agents_fingerprint", table_name="agents")
    op.drop_column("agents", "fingerprint")
