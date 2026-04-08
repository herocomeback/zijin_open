"""Bridge migration for backward compatibility

Revision ID: 20251210b_platform_engine_fields
Revises: 20251210_update_meta_agent_prompt_v3
Create Date: 2025-12-10
"""


# revision identifiers, used by Alembic.
revision = '20251210b_platform_engine_fields'
down_revision = '20251210_update_meta_agent_prompt_v3'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Empty migration - just a bridge to maintain chain compatibility."""
    print("ℹ️  Bridge migration 20251210b -> 20251222")


def downgrade() -> None:
    pass
