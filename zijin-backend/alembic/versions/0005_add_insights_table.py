"""Add insights table

Revision ID: 0005_add_insights_table
Revises: 0004_scheduler_jobs
Create Date: 2025-11-24
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0005_add_insights_table"
down_revision: Union[str, None] = "0004_scheduler_jobs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "insights",
        sa.Column("id", sa.dialects.postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("site_id", sa.dialects.postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("plan_id", sa.dialects.postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("run_id", sa.dialects.postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="open"),
        sa.Column("tags", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("primary_metric", sa.String(length=255), nullable=True),
        sa.Column("next_action", sa.String(length=255), nullable=True),
        sa.Column("fingerprint", sa.String(length=255), nullable=True),
        sa.Column("source", sa.String(length=100), nullable=True),
        sa.Column("meta", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_unique_constraint("uq_insights_fingerprint", "insights", ["fingerprint"])
    op.create_index("idx_insights_site", "insights", ["site_id"])
    op.create_index("idx_insights_plan", "insights", ["plan_id"])
    op.create_index("idx_insights_run", "insights", ["run_id"])


def downgrade() -> None:
    op.drop_index("idx_insights_run", table_name="insights")
    op.drop_index("idx_insights_plan", table_name="insights")
    op.drop_index("idx_insights_site", table_name="insights")
    op.drop_constraint("uq_insights_fingerprint", "insights", type_="unique")
    op.drop_table("insights")
