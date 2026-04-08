"""
Add credential_id to meta-agent and plan-architect tables

Revision ID: 20260109_credential_id
Revises: 20260108_merge_heads
Create Date: 2026-01-09
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = '20260109_credential_id'
down_revision = '20260108_merge_heads'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add credential_id to plan_architect_sessions
    op.add_column(
        'plan_architect_sessions',
        sa.Column(
            'credential_id',
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment='LLM Gateway 凭证 ID，用于指定使用的 LLM Provider 凭证'
        )
    )
    
    # Add credential_id to atomic_agent_templates
    op.add_column(
        'atomic_agent_templates',
        sa.Column(
            'credential_id',
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment='LLM Gateway 凭证 ID，用于生成 Agent 时使用的 LLM Provider 凭证'
        )
    )


def downgrade() -> None:
    op.drop_column('atomic_agent_templates', 'credential_id')
    op.drop_column('plan_architect_sessions', 'credential_id')

