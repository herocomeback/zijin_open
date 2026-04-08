"""
Merge migration heads: 20260117_merge_heads and 20260120_meta_agent_sdk

Revision ID: 20260121_merge_meta_agent_prompt
Revises: ('20260117_merge_heads', '20260120_meta_agent_sdk')
Create Date: 2026-01-21
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '20260121_merge_meta_agent_prompt'
down_revision = ('20260117_merge_heads', '20260120_meta_agent_sdk')  # 合并两个 head
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    合并迁移：此迁移不执行任何数据库操作，仅用于合并两个迁移分支。
    
    分支1: 20260117_merge_heads (合并了 plan_architect 和 snapshots)
    分支2: 20260120_meta_agent_sdk (更新 meta-agent prompt)
    
    现在合并为一个 head。
    """
    # 空操作，仅用于合并迁移链
    pass


def downgrade() -> None:
    """
    合并迁移的 downgrade 也是空操作。
    """
    pass
