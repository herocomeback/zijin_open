"""restore_all_and_add_sensitive_words

Revision ID: 28da355c7227
Revises: b9d69c5ed741
Create Date: 2025-11-25 14:28:02.000202

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '28da355c7227'
down_revision = 'b9d69c5ed741'
branch_labels = None
depends_on = None


def upgrade():
    """
    删除 approvals 表（属于 zijin-backend 管理的表）。
    
    注意：此迁移原本还删除了 LLM Gateway 相关的表（credentials, models, quotas, usage_logs,
    settings, model_routes, gateway_request_logs, idempotency_keys, audit_logs），但这些表
    属于 llm-gateway 服务管理，不应由 zijin-backend 的迁移操作，因此已移除相关操作。
    
    LLM Gateway 表的管理应通过 llm-gateway 服务自己的迁移系统完成。
    """
    # 只删除 zijin-backend 管理的 approvals 表
    op.drop_index(op.f('idx_approvals_run'), table_name='approvals')
    op.drop_index(op.f('idx_approvals_status'), table_name='approvals')
    op.drop_table('approvals')


def downgrade():
    """
    重新创建 approvals 表（属于 zijin-backend 管理的表）。
    
    注意：此迁移的 downgrade 原本还重新创建了 LLM Gateway 相关的表，但这些表属于
    llm-gateway 服务管理，不应由 zijin-backend 的迁移操作，因此已移除相关操作。
    """
    # 只重新创建 zijin-backend 管理的 approvals 表
    op.create_table('approvals',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), autoincrement=False, nullable=False),
    sa.Column('run_id', sa.UUID(), autoincrement=False, nullable=False),
    sa.Column('step_id', sa.VARCHAR(length=100), autoincrement=False, nullable=False),
    sa.Column('title', sa.VARCHAR(length=255), autoincrement=False, nullable=True),
    sa.Column('description', sa.TEXT(), autoincrement=False, nullable=True),
    sa.Column('content_snapshot', postgresql.JSONB(astext_type=sa.Text()), autoincrement=False, nullable=True),
    sa.Column('status', sa.VARCHAR(length=50), server_default=sa.text("'pending'::character varying"), autoincrement=False, nullable=False),
    sa.Column('reviewers', postgresql.ARRAY(sa.VARCHAR()), autoincrement=False, nullable=True),
    sa.Column('reviewed_by', sa.VARCHAR(length=255), autoincrement=False, nullable=True),
    sa.Column('reviewed_at', postgresql.TIMESTAMP(timezone=True), autoincrement=False, nullable=True),
    sa.Column('comment', sa.TEXT(), autoincrement=False, nullable=True),
    sa.Column('rejection_reason', sa.TEXT(), autoincrement=False, nullable=True),
    sa.Column('revision_instructions', sa.TEXT(), autoincrement=False, nullable=True),
    sa.Column('timeout_at', postgresql.TIMESTAMP(timezone=True), autoincrement=False, nullable=True),
    sa.Column('timeout_action', sa.VARCHAR(length=50), autoincrement=False, nullable=True),
    sa.Column('created_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), autoincrement=False, nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('approvals_pkey'))
    )
    op.create_index(op.f('idx_approvals_status'), 'approvals', ['status'], unique=False)
    op.create_index(op.f('idx_approvals_run'), 'approvals', ['run_id'], unique=False)
