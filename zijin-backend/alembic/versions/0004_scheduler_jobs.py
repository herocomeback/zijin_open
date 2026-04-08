"""Add scheduler_jobs table

Revision ID: 0004_scheduler_jobs
Revises: 0003_add_run_retry_fields
Create Date: 2025-01-?? (approx)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0004_scheduler_jobs"
down_revision: Union[str, None] = "0003_add_run_retry_fields"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "scheduler_jobs",
        sa.Column("id", sa.dialects.postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("site_id", sa.dialects.postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("plan_id", sa.dialects.postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("cron", sa.String(length=100), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="active"),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_run_status", sa.String(length=50), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("idx_scheduler_jobs_site", "scheduler_jobs", ["site_id"])
    op.create_index("idx_scheduler_jobs_plan", "scheduler_jobs", ["plan_id"])


def downgrade() -> None:
    op.drop_index("idx_scheduler_jobs_plan", table_name="scheduler_jobs")
    op.drop_index("idx_scheduler_jobs_site", table_name="scheduler_jobs")
    op.drop_table("scheduler_jobs")
