"""
Add plan_architect_session_history table for audit trail

Revision ID: 20260116_session_history
Revises: 20260115_select_validate_prompts
Create Date: 2026-01-16
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = '20260116_session_history'
down_revision = '20260115_select_validate_prompts'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 创建 plan_architect_session_history 表用于审计
    op.create_table(
        'plan_architect_session_history',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column('session_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('plan_architect_sessions.id', ondelete='CASCADE'), nullable=False, comment='关联的 Session ID'),
        sa.Column('stage', sa.String(20), nullable=False, comment='阶段：decompose / select / validate / assemble'),
        sa.Column('action', sa.String(50), nullable=False, comment='操作类型：execute / override / confirm / accept / reject'),
        sa.Column('input_data', postgresql.JSONB(astext_type=sa.Text()), nullable=True, comment='输入数据（该阶段的输入参数）'),
        sa.Column('output_data', postgresql.JSONB(astext_type=sa.Text()), nullable=True, comment='输出数据（该阶段的输出结果）'),
        sa.Column('llm_call_metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=True, comment='LLM 调用元数据（model, tokens, cost 等）'),
        sa.Column('user_modifications', postgresql.JSONB(astext_type=sa.Text()), nullable=True, comment='用户修改内容（如果有）'),
        sa.Column('error_info', postgresql.JSONB(astext_type=sa.Text()), nullable=True, comment='错误信息（如果失败）'),
        sa.Column('created_by', sa.String(255), nullable=True, comment='操作人（用户 ID 或 email）'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    
    # 创建索引
    op.create_index('idx_session_history_session', 'plan_architect_session_history', ['session_id'])
    op.create_index('idx_session_history_stage', 'plan_architect_session_history', ['stage'])
    op.create_index('idx_session_history_created', 'plan_architect_session_history', ['created_at'])


def downgrade() -> None:
    op.drop_index('idx_session_history_created', table_name='plan_architect_session_history')
    op.drop_index('idx_session_history_stage', table_name='plan_architect_session_history')
    op.drop_index('idx_session_history_session', table_name='plan_architect_session_history')
    op.drop_table('plan_architect_session_history')
