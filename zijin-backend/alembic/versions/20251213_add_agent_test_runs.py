"""
Add agent test runs tables

Revision ID: 20251213_add_agent_test_runs
Revises: 20260117_merge_heads
Create Date: 2025-12-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = '20251213_add_agent_test_runs'
down_revision = '20260117_merge_heads'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ==========================
    # 1. 创建 agent_test_runs 表
    # ==========================
    op.create_table(
        'agent_test_runs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('agent_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('atomic_agents.id', ondelete='CASCADE'), nullable=False),
        sa.Column('version_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('atomic_agent_versions.id', ondelete='SET NULL'), nullable=True),
        
        # 测试配置
        sa.Column('test_input', postgresql.JSONB(astext_type=sa.Text()), nullable=False, comment='用户输入'),
        sa.Column('credential_id', postgresql.UUID(as_uuid=True), nullable=True, comment='全局默认 LLM 凭证'),
        sa.Column('node_config_overrides', postgresql.JSONB(astext_type=sa.Text()), nullable=True, comment='节点级 LLM 配置覆盖'),
        sa.Column('timeout_seconds', sa.Integer(), nullable=False, server_default=sa.text('120'), comment='执行超时（秒）'),
        sa.Column('commit_sha', sa.String(length=64), nullable=True, comment='测试的代码版本'),
        sa.Column('branch', sa.String(length=128), nullable=False, server_default='main', comment='分支'),
        
        # 执行状态
        sa.Column('status', sa.String(length=32), nullable=False, server_default='pending', comment='pending | running | completed | failed | timeout | canceled'),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        
        # 执行结果
        sa.Column('output', postgresql.JSONB(astext_type=sa.Text()), nullable=True, comment='Agent 输出'),
        sa.Column('error_message', sa.Text(), nullable=True, comment='错误信息'),
        sa.Column('error_type', sa.String(length=128), nullable=True, comment='错误类型'),
        sa.Column('stdout', sa.Text(), nullable=True, comment='标准输出'),
        sa.Column('stderr', sa.Text(), nullable=True, comment='标准错误'),
        
        # LLM 调用追踪
        sa.Column('llm_calls', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb"), comment='LLM 调用记录列表'),
        sa.Column('total_tokens', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('total_cost_usd', sa.Numeric(10, 6), nullable=False, server_default=sa.text('0')),
        
        # 执行指标
        sa.Column('execution_time_ms', sa.Integer(), nullable=True, comment='总执行耗时（毫秒）'),
        sa.Column('code_fetch_time_ms', sa.Integer(), nullable=True, comment='代码拉取耗时（毫秒）'),
        
        # 元数据
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=True, comment='触发用户'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    
    # 添加检查约束
    op.execute("""
        ALTER TABLE agent_test_runs
        ADD CONSTRAINT ck_test_run_status
        CHECK (status IN ('pending', 'running', 'completed', 'failed', 'timeout', 'canceled'))
    """)
    
    # 创建索引
    op.create_index('idx_agent_test_runs_agent_id', 'agent_test_runs', ['agent_id'])
    op.create_index('idx_agent_test_runs_status', 'agent_test_runs', ['status'])
    op.create_index('idx_agent_test_runs_created_at', 'agent_test_runs', ['created_at'], postgresql_ops={'created_at': 'DESC'})
    
    # ==========================
    # 2. 创建 agent_test_run_events 表
    # ==========================
    op.create_table(
        'agent_test_run_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('run_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('agent_test_runs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('event_type', sa.String(length=64), nullable=False, comment='test_started | test_completed | test_failed | test_timeout | test_canceled'),
        sa.Column('payload', postgresql.JSONB(astext_type=sa.Text()), nullable=True, comment='事件负载'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    
    # 创建索引
    op.create_index('idx_agent_test_run_events_run_id', 'agent_test_run_events', ['run_id'])


def downgrade() -> None:
    op.drop_index('idx_agent_test_run_events_run_id', table_name='agent_test_run_events')
    op.drop_table('agent_test_run_events')
    
    op.drop_index('idx_agent_test_runs_created_at', table_name='agent_test_runs')
    op.drop_index('idx_agent_test_runs_status', table_name='agent_test_runs')
    op.drop_index('idx_agent_test_runs_agent_id', table_name='agent_test_runs')
    op.execute('ALTER TABLE agent_test_runs DROP CONSTRAINT IF EXISTS ck_test_run_status')
    op.drop_table('agent_test_runs')
