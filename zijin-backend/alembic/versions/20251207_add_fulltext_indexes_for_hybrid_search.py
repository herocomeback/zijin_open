"""Add fulltext indexes for hybrid search

Revision ID: 20251207_fulltext
Revises: fc72f56d112c
Create Date: 2025-12-07 01:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '20251207_fulltext'
down_revision = 'fc72f56d112c'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 为 standard_tools 创建全文索引
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_standard_tools_fts
        ON standard_tools
        USING gin(to_tsvector('simple', coalesce(name,'') || ' ' || coalesce(description,'')));
    """)
    
    # 为 atomic_agents 创建全文索引
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_atomic_agents_fts
        ON atomic_agents
        USING gin(to_tsvector('simple', coalesce(name,'') || ' ' || coalesce(description,'')));
    """)
    
    # 为 atomic_agent_templates 创建全文索引
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_atomic_agent_templates_fts
        ON atomic_agent_templates
        USING gin(to_tsvector('simple', coalesce(name,'') || ' ' || coalesce(description,'')));
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_atomic_agent_templates_fts")
    op.execute("DROP INDEX IF EXISTS idx_atomic_agents_fts")
    op.execute("DROP INDEX IF EXISTS idx_standard_tools_fts")

