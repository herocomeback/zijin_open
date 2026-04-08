"""
Add meta-agent version snapshots support

Revision ID: 20251215_add_snapshots
Revises: 20260110_merge_review_heads
Create Date: 2025-12-15
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = '20251215_add_snapshots'
down_revision = '20260110_merge_review_heads'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ==========================
    # 1. 创建 meta_agent_snapshots 表
    # ==========================
    op.create_table(
        'meta_agent_snapshots',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('agent_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('atomic_agents.id', ondelete='CASCADE'), nullable=False),
        
        # 版本信息
        sa.Column('version', sa.String(length=50), nullable=False, comment='语义化版本号，如 v1.0.0, v1.1.0'),
        sa.Column('snapshot_type', sa.String(length=20), nullable=False, comment='design | release'),
        
        # Git 关联
        sa.Column('git_tag', sa.String(length=100), nullable=False, comment='完整 tag 名，如 design/v1.0, release/v1.0'),
        sa.Column('git_commit_sha', sa.String(length=40), nullable=False, comment='commit SHA'),
        
        # 快照内容
        sa.Column('topology_snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=False, comment='拓扑图数据'),
        sa.Column('input_schema', postgresql.JSONB(astext_type=sa.Text()), nullable=True, comment='输入参数 JSON Schema'),
        sa.Column('output_schema', postgresql.JSONB(astext_type=sa.Text()), nullable=True, comment='输出参数 JSON Schema'),
        sa.Column('dependencies', postgresql.JSONB(astext_type=sa.Text()), nullable=True, comment='依赖的其他 Agent/工具'),
        sa.Column('code_stats', postgresql.JSONB(astext_type=sa.Text()), nullable=True, comment='代码统计（文件数、行数等）'),
        
        # 元信息
        sa.Column('description', sa.Text(), nullable=True, comment='版本说明'),
        sa.Column('source', sa.String(length=20), nullable=False, server_default='human_refined', comment='ai_generated | human_refined'),
        
        # 审计字段
        sa.Column('created_by', sa.String(length=255), nullable=True, comment='创建者（用户名或 email）'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        
        # 约束：同一个 Agent 的同一个 Tag 只能有一条记录
        sa.UniqueConstraint('agent_id', 'git_tag', name='uq_snapshot_agent_tag'),
    )
    
    # 添加检查约束
    op.execute("""
        ALTER TABLE meta_agent_snapshots
        ADD CONSTRAINT ck_snapshot_type
        CHECK (snapshot_type IN ('design', 'release'))
    """)
    
    op.execute("""
        ALTER TABLE meta_agent_snapshots
        ADD CONSTRAINT ck_snapshot_source
        CHECK (source IN ('ai_generated', 'human_refined'))
    """)
    
    # 创建索引
    op.create_index('idx_snapshots_agent_id', 'meta_agent_snapshots', ['agent_id'])
    op.create_index('idx_snapshots_type', 'meta_agent_snapshots', ['snapshot_type'])
    op.create_index('idx_snapshots_version', 'meta_agent_snapshots', ['version'])
    # PostgreSQL 的 btree 索引本身支持降序扫描，直接创建普通索引即可
    op.create_index('idx_snapshots_created_at', 'meta_agent_snapshots', ['created_at'])
    
    # ==========================
    # 2. 给 atomic_agents 表添加字段
    # ==========================
    op.add_column(
        'atomic_agents',
        sa.Column('latest_release_version', sa.String(length=50), nullable=True, comment='最新发布版本号，用于快速查询')
    )
    op.add_column(
        'atomic_agents',
        sa.Column('latest_release_snapshot_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('meta_agent_snapshots.id', ondelete='SET NULL'), nullable=True, comment='最新发布版本的快照 ID')
    )
    
    # 创建索引
    op.create_index('idx_atomic_agents_latest_release', 'atomic_agents', ['latest_release_snapshot_id'])


def downgrade() -> None:
    # 1. 删除 atomic_agents 表的新字段和索引
    op.drop_index('idx_atomic_agents_latest_release', table_name='atomic_agents')
    op.drop_column('atomic_agents', 'latest_release_snapshot_id')
    op.drop_column('atomic_agents', 'latest_release_version')
    
    # 2. 删除约束
    op.execute("ALTER TABLE meta_agent_snapshots DROP CONSTRAINT IF EXISTS ck_snapshot_source")
    op.execute("ALTER TABLE meta_agent_snapshots DROP CONSTRAINT IF EXISTS ck_snapshot_type")
    
    # 3. 删除索引
    op.drop_index('idx_snapshots_created_at', table_name='meta_agent_snapshots')
    op.drop_index('idx_snapshots_version', table_name='meta_agent_snapshots')
    op.drop_index('idx_snapshots_type', table_name='meta_agent_snapshots')
    op.drop_index('idx_snapshots_agent_id', table_name='meta_agent_snapshots')
    
    # 4. 删除表
    op.drop_table('meta_agent_snapshots')
