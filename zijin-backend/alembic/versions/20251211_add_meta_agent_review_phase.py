"""
Add meta-agent review phase support

Revision ID: 20251211_review_phase
Revises: 20260109_credential_id
Create Date: 2025-12-11
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = '20251211_review_phase'
down_revision = '20260109_credential_id'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ==========================
    # 1. 创建 meta_agent_reviews 表
    # ==========================
    op.create_table(
        'meta_agent_reviews',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('agent_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('atomic_agents.id', ondelete='CASCADE'), nullable=False),
        sa.Column('decision_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('meta_agent_decisions.id', ondelete='SET NULL'), nullable=True),
        
        # 审查类型
        sa.Column('review_type', sa.String(length=32), nullable=False, comment='initial_review, release_review, manual_review'),
        
        # 审查输入
        sa.Column('source', sa.String(length=32), nullable=False, comment='generated, gitea'),
        sa.Column('commit_sha', sa.String(length=64), nullable=True),
        sa.Column('code_snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=True, comment='代码快照'),
        
        # 审查结果
        sa.Column('summary', postgresql.JSONB(astext_type=sa.Text()), nullable=False, comment='completeness_score, quality_score, etc.'),
        sa.Column('issues', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='[]', comment='问题列表'),
        sa.Column('suggestions', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='[]', comment='改进建议列表'),
        sa.Column('passed', sa.Boolean(), nullable=True, comment='是否通过（仅 release_review 有值）'),
        sa.Column('release_decision', postgresql.JSONB(astext_type=sa.Text()), nullable=True, comment='发布决策（仅 release_review 有值）：allowed, reason, conditions'),
        
        # LLM 调用信息
        sa.Column('llm_model', sa.String(length=64), nullable=True),
        sa.Column('llm_prompt', sa.Text(), nullable=True),
        sa.Column('llm_response', sa.Text(), nullable=True),
        sa.Column('llm_tokens_used', sa.Integer(), nullable=True),
        sa.Column('llm_cost_usd', sa.Numeric(10, 6), nullable=True),
        
        # 时间信息
        sa.Column('review_time_ms', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        
        # 唯一约束：同一 agent、同一类型、同一 commit 只保留一条记录
        sa.UniqueConstraint('agent_id', 'review_type', 'commit_sha', name='uq_agent_review_type_commit'),
    )
    
    op.create_index('idx_reviews_agent_id', 'meta_agent_reviews', ['agent_id'])
    op.create_index('idx_reviews_type', 'meta_agent_reviews', ['review_type'])
    op.create_index('idx_reviews_created_at', 'meta_agent_reviews', ['created_at'])
    
    # ==========================
    # 2. 更新 atomic_agent_versions 表
    # ==========================
    
    # 2.1 更新 status 默认值：beta -> draft
    op.alter_column(
        'atomic_agent_versions',
        'status',
        server_default='draft',
        existing_type=sa.String(length=50),
        existing_nullable=False,
    )
    
    # 2.2 迁移现有数据：beta -> draft
    op.execute("""
        UPDATE atomic_agent_versions 
        SET status = 'draft' 
        WHERE status = 'beta'
    """)
    
    # 2.3 添加新字段
    op.add_column(
        'atomic_agent_versions',
        sa.Column('last_review_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('meta_agent_reviews.id', ondelete='SET NULL'), nullable=True, comment='最后一次审查 ID')
    )
    op.add_column(
        'atomic_agent_versions',
        sa.Column('published_by', sa.String(length=255), nullable=True, comment='发布人')
    )
    op.add_column(
        'atomic_agent_versions',
        sa.Column('deprecated_at', sa.DateTime(timezone=True), nullable=True, comment='弃用时间')
    )
    op.add_column(
        'atomic_agent_versions',
        sa.Column('deprecated_by', sa.String(length=255), nullable=True, comment='弃用人')
    )
    op.add_column(
        'atomic_agent_versions',
        sa.Column('deprecation_reason', sa.Text(), nullable=True, comment='弃用原因')
    )
    
    # 2.4 添加状态约束（可选，用于数据完整性）
    op.execute("""
        ALTER TABLE atomic_agent_versions
        ADD CONSTRAINT chk_version_status
        CHECK (status IN ('draft', 'pending_review', 'published', 'deprecated'))
    """)


def downgrade() -> None:
    # 删除约束
    op.execute("ALTER TABLE atomic_agent_versions DROP CONSTRAINT IF EXISTS chk_version_status")
    
    # 删除新增字段
    op.drop_column('atomic_agent_versions', 'deprecation_reason')
    op.drop_column('atomic_agent_versions', 'deprecated_by')
    op.drop_column('atomic_agent_versions', 'deprecated_at')
    op.drop_column('atomic_agent_versions', 'published_by')
    op.drop_column('atomic_agent_versions', 'last_review_id')
    
    # 恢复 status 默认值
    op.alter_column(
        'atomic_agent_versions',
        'status',
        server_default='beta',
        existing_type=sa.String(length=50),
        existing_nullable=False,
    )
    
    # 恢复现有数据：draft -> beta（如果之前是 beta）
    op.execute("""
        UPDATE atomic_agent_versions 
        SET status = 'beta' 
        WHERE status = 'draft'
    """)
    
    # 删除表
    op.drop_index('idx_reviews_created_at', table_name='meta_agent_reviews')
    op.drop_index('idx_reviews_type', table_name='meta_agent_reviews')
    op.drop_index('idx_reviews_agent_id', table_name='meta_agent_reviews')
    op.drop_table('meta_agent_reviews')

