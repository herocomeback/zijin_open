"""merge migration heads

Revision ID: 20260108_merge_heads
Revises: ('9f3be8f3c4c1', '20260107_add_plan_runs_metrics')
Create Date: 2026-01-08 12:00:00.000000

合并两个迁移链的 head：
- 9f3be8f3c4c1 (add_agent_fingerprint) - 旧架构链
- 20260107_add_plan_runs_metrics - 新架构链

这是一个空迁移，仅用于合并两个分支。
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '20260108_merge_heads'
down_revision = ('9f3be8f3c4c1', '20260107_add_plan_runs_metrics')  # 多个父版本
branch_labels = None
depends_on = None


def upgrade():
    # 这是一个合并迁移，不需要执行任何操作
    # 两个分支的迁移已经各自完成了所需的表结构变更
    pass


def downgrade():
    # 合并迁移的降级也不需要操作
    pass

