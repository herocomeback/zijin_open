"""add_site_groups_and_plan_visibility

Revision ID: 41d7b9e0c9ed
Revises: 28da355c7227
Create Date: 2025-11-25 15:04:41.469487

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '41d7b9e0c9ed'
down_revision = '28da355c7227'
branch_labels = None
depends_on = None


def upgrade():
    """
    空迁移。
    
    site_groups、site_group_memberships 表和 plans.visibility 列已在其他迁移中创建
    (e1e1e1e1e1e1_fix_missing_schema.py 和 f1f1f1f1f1f1_fix_all.py)。
    此迁移保留在迁移链中仅用于保持迁移历史的一致性。
    """
    pass


def downgrade():
    """
    空迁移，因为 upgrade 也是空的。
    
    相关表和列的删除应通过其他迁移完成。
    """
    pass

