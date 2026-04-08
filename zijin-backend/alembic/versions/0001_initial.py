"""
Initial schema: agents, sites, plans, runs, run_events, artifacts

Revision ID: 0001_initial
Revises: 
Create Date: 2025-11-18
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 确保扩展可用
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    # agents
    op.create_table(
        "agents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("module", sa.String(length=100), nullable=False),
        sa.Column("agent_id", sa.String(length=100), nullable=False),
        sa.Column("version", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="beta"),
        sa.Column("name", sa.String(length=255)),
        sa.Column("description", sa.Text()),
        sa.Column("capabilities", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("dependencies", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("entry_point", sa.String(length=512), nullable=False),
        sa.Column("input_schema", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("output_schema", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("cost_tier", sa.String(length=50)),
        sa.Column("health_status", sa.String(length=50), nullable=False, server_default="healthy"),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True)),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("module", "agent_id", "version", name="uq_agents_module_id_version"),
    )
    op.create_index("idx_agents_module", "agents", ["module"]) 

    # sites
    op.create_table(
        "sites",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("url", sa.String(length=512), nullable=False, unique=True),
        sa.Column("constitution", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("default_plan_id", postgresql.UUID(as_uuid=True)),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="active"),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    # plans
    op.create_table(
        "plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("version", sa.String(length=50), nullable=False),
        sa.Column("definition", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="active"),
        sa.Column("created_by", sa.String(length=255)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("name", "version", name="uq_plans_name_version"),
    )

    # runs
    op.create_table(
        "runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("site_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("plan_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="pending"),
        sa.Column("initial_input", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("final_output", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("metrics", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("error", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("idx_runs_status", "runs", ["status"]) 
    op.create_index("idx_runs_site_id", "runs", ["site_id"]) 

    # run_events
    op.create_table(
        "run_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("node_id", sa.String(length=255)),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("idx_run_events_run_id_timestamp", "run_events", ["run_id", "timestamp"]) 

    # artifacts
    op.create_table(
        "artifacts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("node_id", sa.String(length=255)),
        sa.Column("artifact_type", sa.String(length=100), nullable=False),
        sa.Column("uri", sa.String(length=1024), nullable=False),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("artifacts")
    op.drop_index("idx_run_events_run_id_timestamp", table_name="run_events")
    op.drop_table("run_events")
    op.drop_index("idx_runs_site_id", table_name="runs")
    op.drop_index("idx_runs_status", table_name="runs")
    op.drop_table("runs")
    op.drop_table("plans")
    op.drop_table("sites")
    op.drop_index("idx_agents_module", table_name="agents")
    op.drop_table("agents")

