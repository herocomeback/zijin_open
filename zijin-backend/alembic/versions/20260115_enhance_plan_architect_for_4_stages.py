"""
Enhance plan_architect_sessions table for 4-stage workflow (decompose, select, validate, assemble)

Revision ID: 20260115_4stages
Revises: 20260110_merge_review_heads
Create Date: 2026-01-15
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = '20260115_4stages'
down_revision = '20260110_merge_review_heads'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 扩展 plan_architect_sessions 表以支持 4 节点流程
    
    # 1. 添加新字段存储各阶段结果
    op.add_column(
        'plan_architect_sessions',
        sa.Column(
            'candidate_agents',
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment='Agent 检索结果（新增）- 每个任务的候选 Agent 列表'
        )
    )
    
    op.add_column(
        'plan_architect_sessions',
        sa.Column(
            'select_result',
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment='select 节点输出（新增）- Agent 选择结果和理由'
        )
    )
    
    op.add_column(
        'plan_architect_sessions',
        sa.Column(
            'validate_result',
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment='validate 节点输出（新增）- Schema 兼容性校验结果和适配器建议'
        )
    )
    
    # 2. 扩展 user_modifications 字段用途（重命名或添加注释说明它用于各阶段的用户修改）
    # 保持原字段名，只添加注释
    op.alter_column(
        'plan_architect_sessions',
        'user_modifications',
        comment='用户在各阶段的修改记录（包括 decompose/select/validate/assemble 各阶段）',
        existing_type=postgresql.JSONB(astext_type=sa.Text()),
        existing_nullable=True
    )
    
    # 3. 添加错误阶段字段
    op.add_column(
        'plan_architect_sessions',
        sa.Column(
            'error_stage',
            sa.String(length=20),
            nullable=True,
            comment='出错的阶段（新增）- decompose / select / validate / assemble'
        )
    )
    
    # 4. 扩展 status 字段以支持新状态
    # 由于 PostgreSQL 不支持直接修改 CHECK 约束，我们需要：
    # 1) 删除旧的约束
    # 2) 添加新约束
    
    # 先获取当前约束名（PostgreSQL 会自动生成）
    op.execute("""
        ALTER TABLE plan_architect_sessions 
        DROP CONSTRAINT IF EXISTS plan_architect_sessions_status_check;
    """)
    
    # 添加新的状态约束（包含所有新旧状态）
    op.execute("""
        ALTER TABLE plan_architect_sessions 
        ADD CONSTRAINT plan_architect_sessions_status_check 
        CHECK (status IN (
            'created',      -- 初始状态
            'decomposing',  -- 正在分解
            'decomposed',   -- 分解完成，等待用户确认
            'selecting',    -- 正在选择 Agent（新增）
            'selected',     -- 选择完成，等待用户确认（新增）
            'validating',   -- 正在校验 Schema（新增）
            'validated',    -- 校验完成，等待用户确认（新增）
            'assembling',   -- 正在组装 Plan
            'proposed',     -- Plan 已生成，等待用户确认
            'thinking',     -- 兼容旧状态
            'accepted',     -- 用户已接受
            'rejected',     -- 用户已拒绝
            'completed',    -- 流程完成（Plan 已创建）
            'error'         -- 出错
        ));
    """)
    
    # 5. 添加索引以支持新字段查询
    op.create_index(
        'idx_plan_architect_sessions_error_stage',
        'plan_architect_sessions',
        ['error_stage'],
        postgresql_where=sa.text("error_stage IS NOT NULL")
    )


def downgrade() -> None:
    # 删除索引
    op.drop_index('idx_plan_architect_sessions_error_stage', table_name='plan_architect_sessions')
    
    # 恢复旧的状态约束
    op.execute("""
        ALTER TABLE plan_architect_sessions 
        DROP CONSTRAINT IF EXISTS plan_architect_sessions_status_check;
    """)
    
    op.execute("""
        ALTER TABLE plan_architect_sessions 
        ADD CONSTRAINT plan_architect_sessions_status_check 
        CHECK (status IN ('thinking', 'proposed', 'accepted', 'rejected', 'completed', 'error'));
    """)
    
    # 删除新字段
    op.drop_column('plan_architect_sessions', 'error_stage')
    op.drop_column('plan_architect_sessions', 'validate_result')
    op.drop_column('plan_architect_sessions', 'select_result')
    op.drop_column('plan_architect_sessions', 'candidate_agents')
    
    # 恢复 user_modifications 字段注释
    op.alter_column(
        'plan_architect_sessions',
        'user_modifications',
        comment=None,
        existing_type=postgresql.JSONB(astext_type=sa.Text()),
        existing_nullable=True
    )
