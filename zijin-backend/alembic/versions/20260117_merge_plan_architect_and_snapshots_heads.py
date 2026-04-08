"""
Merge migration heads: 20251215_add_snapshots and 20260116_session_history

Revision ID: 20260117_merge_heads
Revises: ('20251215_add_snapshots', '20260116_session_history')
Create Date: 2026-01-17
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '20260117_merge_heads'
down_revision = ('20251215_add_snapshots', '20260116_session_history')  # 合并两个 head
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    合并迁移：此迁移不执行任何数据库操作，仅用于合并两个迁移分支。
    
    分支1: 20260110_merge_review_heads -> 20251215_add_snapshots
    分支2: 20260110_merge_review_heads -> 20260115_4stages -> 20260115_select_validate_prompts -> 20260116_session_history
    
    两个分支都从 20260110_merge_review_heads 分出，现在合并为一个 head。
    """
    # 空操作，仅用于合并迁移链
    pass


def downgrade() -> None:
    """
    合并迁移的 downgrade 也是空操作。
    """
    pass
