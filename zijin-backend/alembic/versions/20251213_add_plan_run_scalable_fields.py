"""
Add scalable executor worker fields to plan_runs

Revision ID: 20251213_add_plan_run_scalable_fields
Revises: 20251213_add_agent_test_runs
Create Date: 2025-12-13
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '20251213_add_plan_run_scalable_fields'
down_revision = '20251213_add_agent_test_runs'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ==========================
    # 添加可扩展执行器 Worker 相关字段
    # ==========================
    op.add_column(
        'plan_runs',
        sa.Column('retry_count', sa.Integer(), nullable=False, server_default=sa.text('0'), comment='重试次数')
    )
    op.add_column(
        'plan_runs',
        sa.Column('worker_id', sa.String(length=64), nullable=True, comment='执行 Worker ID')
    )
    op.add_column(
        'plan_runs',
        sa.Column('execution_mode', sa.String(length=20), nullable=False, server_default='production', comment='执行模式：test (backend内置队列) | production (Redis队列+executor-worker)')
    )
    
    # 添加检查约束
    op.execute("""
        ALTER TABLE plan_runs
        ADD CONSTRAINT ck_plan_run_execution_mode
        CHECK (execution_mode IN ('test', 'production'))
    """)
    
    # 创建索引
    op.create_index('idx_plan_runs_worker_id', 'plan_runs', ['worker_id'])
    op.create_index('idx_plan_runs_execution_mode', 'plan_runs', ['execution_mode'])


def downgrade() -> None:
    op.drop_index('idx_plan_runs_execution_mode', table_name='plan_runs')
    op.drop_index('idx_plan_runs_worker_id', table_name='plan_runs')
    op.execute('ALTER TABLE plan_runs DROP CONSTRAINT IF EXISTS ck_plan_run_execution_mode')
    op.drop_column('plan_runs', 'execution_mode')
    op.drop_column('plan_runs', 'worker_id')
    op.drop_column('plan_runs', 'retry_count')
