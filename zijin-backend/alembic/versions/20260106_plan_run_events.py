"""Add plan_run_events table for plan_runs SSE"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "20260106_plan_run_events"
down_revision = "20251219_atomic_site_plan"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "plan_run_events",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("plan_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("node_id", sa.String(length=255)),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index(
        "idx_plan_run_events_run_id_timestamp",
        "plan_run_events",
        ["run_id", "timestamp"],
    )


def downgrade():
    op.drop_index("idx_plan_run_events_run_id_timestamp", table_name="plan_run_events")
    op.drop_table("plan_run_events")

