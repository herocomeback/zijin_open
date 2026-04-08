"""
Add retry metadata columns to runs

Revision ID: 0003_add_run_retry_fields
Revises: 0002_add_plan_description
Create Date: 2025-12-06
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0003_add_run_retry_fields"
down_revision = "0002_add_plan_description"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("runs", sa.Column("parent_run_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("runs", sa.Column("retry_from_node", sa.String(length=255), nullable=True))
    op.create_index("idx_runs_parent_run_id", "runs", ["parent_run_id"])


def downgrade() -> None:
    op.drop_index("idx_runs_parent_run_id", table_name="runs")
    op.drop_column("runs", "retry_from_node")
    op.drop_column("runs", "parent_run_id")
