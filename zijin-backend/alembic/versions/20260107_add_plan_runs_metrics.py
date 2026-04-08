"""add plan_runs metrics column

Revision ID: 20260107_add_plan_runs_metrics
Revises: 20260106_plan_run_events
Create Date: 2026-01-07 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '20260107_add_plan_runs_metrics'
down_revision = '20260106_plan_run_events'
branch_labels = None
depends_on = None


def upgrade():
    # 添加 metrics JSONB 列
    op.add_column(
        'plan_runs',
        sa.Column('metrics', postgresql.JSONB(astext_type=sa.Text()), nullable=True, comment='运行指标（token、cost、latency 等）')
    )


def downgrade():
    op.drop_column('plan_runs', 'metrics')

