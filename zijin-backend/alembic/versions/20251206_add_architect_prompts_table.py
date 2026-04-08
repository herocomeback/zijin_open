"""
Add architect_prompts table for Meta-Agent and Plan-Agent prompt configuration

Revision ID: 20251206_architect_prompts
Revises: 20260109_credential_id
Create Date: 2025-12-06
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = '20251206_architect_prompts'
down_revision = '20260109_credential_id'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'architect_prompts',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('key', sa.String(50), nullable=False),
        sa.Column('agent_type', sa.String(30), nullable=False, comment='架构师类型：meta_agent / plan_architect'),
        sa.Column('stage', sa.String(50), nullable=False, comment='阶段标识：generate / decompose / assemble'),
        sa.Column('name', sa.String(100), comment='显示名称'),
        sa.Column('description', sa.Text(), comment='阶段描述'),
        sa.Column('system_prompt', sa.Text(), nullable=False, comment='System Prompt'),
        sa.Column('user_prompt_template', sa.Text(), comment='User Prompt 模板（支持变量）'),
        sa.Column('model_alias', sa.String(100), nullable=False, server_default='gpt-4o-mini', comment='LLM 模型'),
        sa.Column('temperature', sa.Float(), nullable=False, server_default='0.7', comment='温度参数'),
        sa.Column('max_tokens', sa.Integer(), nullable=False, server_default='2000', comment='最大 Token 数'),
        sa.Column('variables', postgresql.JSONB(), comment='该阶段可用的变量说明（前端展示用）'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true', comment='是否激活'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.UniqueConstraint('key', name='uq_architect_prompts_key'),
        sa.UniqueConstraint('agent_type', 'stage', name='uq_architect_prompt_type_stage'),
    )
    
    # 创建索引
    op.create_index('idx_architect_prompts_agent_type', 'architect_prompts', ['agent_type'])
    op.create_index('idx_architect_prompts_stage', 'architect_prompts', ['stage'])
    op.create_index('idx_architect_prompts_active', 'architect_prompts', ['is_active'])


def downgrade() -> None:
    op.drop_index('idx_architect_prompts_active', table_name='architect_prompts')
    op.drop_index('idx_architect_prompts_stage', table_name='architect_prompts')
    op.drop_index('idx_architect_prompts_agent_type', table_name='architect_prompts')
    op.drop_table('architect_prompts')

