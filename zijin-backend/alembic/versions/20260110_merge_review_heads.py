"""
Merge migration heads: 20251211_seed_review_prompts and 20251210c_force_update_prompt

Revision ID: 20260110_merge_review_heads
Revises: ('20251211_seed_review_prompts', '20251210c_force_update_prompt')
Create Date: 2026-01-10
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '20260110_merge_review_heads'
down_revision = ('20251211_seed_review_prompts', '20251210c_force_update_prompt')  # 合并两个 head
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    合并迁移：此迁移不执行任何数据库操作，仅用于合并两个迁移分支。
    
    分支1: 20251211_review_phase -> 20251211_seed_review_prompts
    分支2: 20251206_architect_prompts -> ... -> 20251210c_force_update_prompt
    
    两个分支都从 20260109_credential_id 分出，现在合并为一个 head。
    """
    # 空操作，仅用于合并迁移链
    pass


def downgrade() -> None:
    """
    降级：空操作
    """
    pass

