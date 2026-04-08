"""add prompt lifecycle tables

Revision ID: 7b2c5d6e90ab
Revises: add_run_traces
Create Date: 2025-12-05 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = '7b2c5d6e90ab'
down_revision = 'add_run_traces'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'agent_prompt_snapshots',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('agent_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('agents.id', ondelete='CASCADE'), nullable=False),
        sa.Column('agent_version', sa.String(length=50), nullable=False),
        sa.Column('slot_name', sa.String(length=100), nullable=False),
        sa.Column('prompt_content', sa.Text(), nullable=False),
        sa.Column('prompt_hash', sa.String(length=64), nullable=False),
        sa.Column('semantic_hash', sa.String(length=32), nullable=True),
        sa.Column('system_prompt', sa.Text(), nullable=True),
        sa.Column('user_prompt_template', sa.Text(), nullable=True),
        sa.Column('variables', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('agent_id', 'agent_version', 'slot_name', name='uq_agent_version_slot'),
    )
    op.create_index('idx_prompt_snapshot_agent', 'agent_prompt_snapshots', ['agent_id'], unique=False)
    op.create_index('idx_prompt_snapshot_hash', 'agent_prompt_snapshots', ['prompt_hash'], unique=False)
    op.create_index('idx_prompt_snapshot_version', 'agent_prompt_snapshots', ['agent_version'], unique=False)

    op.create_table(
        'agent_config_history',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('agent_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('agents.id', ondelete='CASCADE'), nullable=False),
        sa.Column('version', sa.String(length=50), nullable=False),
        sa.Column('change_type', sa.String(length=50), nullable=False),
        sa.Column('config_snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('changed_by', sa.String(length=100), nullable=True),
        sa.Column('change_reason', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('idx_config_history_agent', 'agent_config_history', ['agent_id'], unique=False)
    op.create_index('idx_config_history_version', 'agent_config_history', ['version'], unique=False)
    op.create_index('idx_config_history_type', 'agent_config_history', ['change_type'], unique=False)


def downgrade():
    op.drop_index('idx_config_history_type', table_name='agent_config_history')
    op.drop_index('idx_config_history_version', table_name='agent_config_history')
    op.drop_index('idx_config_history_agent', table_name='agent_config_history')
    op.drop_table('agent_config_history')

    op.drop_index('idx_prompt_snapshot_version', table_name='agent_prompt_snapshots')
    op.drop_index('idx_prompt_snapshot_hash', table_name='agent_prompt_snapshots')
    op.drop_index('idx_prompt_snapshot_agent', table_name='agent_prompt_snapshots')
    op.drop_table('agent_prompt_snapshots')
