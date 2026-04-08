"""
Add description column to plans table

Revision ID: 0002_add_plan_description
Revises: 0001_initial
Create Date: 2025-12-06
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0002_add_plan_description"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("plans", sa.Column("description", sa.Text(), nullable=True))
    op.alter_column("plans", "status", server_default="draft")
    op.execute("UPDATE plans SET status='draft' WHERE status IS NULL OR status=''")


def downgrade() -> None:
    op.alter_column("plans", "status", server_default="active")
    op.drop_column("plans", "description")
