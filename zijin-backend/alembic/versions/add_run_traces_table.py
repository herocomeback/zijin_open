"""add run_traces table

Revision ID: add_run_traces
Revises: 2a3b4c5d6e7f
Create Date: 2025-12-01 23:50:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = 'add_run_traces'
down_revision = '2a3b4c5d6e7f'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'run_traces',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('run_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('step_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('agent_key', sa.String(length=255), nullable=False),
        sa.Column('agent_version', sa.String(length=50), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('duration_ms', sa.Integer(), nullable=True),
        sa.Column('node_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('llm_call_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('total_tokens', sa.Integer(), server_default='0', nullable=False),
        sa.Column('total_cost_usd', sa.Numeric(10, 6), server_default='0', nullable=False),
        sa.Column('minio_bucket', sa.String(length=255), nullable=False),
        sa.Column('minio_path', sa.String(length=512), nullable=False),
        sa.Column('trace_size_bytes', sa.Integer(), nullable=True),
        sa.Column('error_type', sa.String(length=255), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['run_id'], ['runs.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('run_id', 'step_id', name='uq_run_traces_run_step')  # 幂等性约束
    )
    op.create_index('idx_run_traces_run_id', 'run_traces', ['run_id'], unique=False)
    op.create_index('idx_run_traces_step_id', 'run_traces', ['step_id'], unique=False)
    op.create_index('idx_run_traces_agent_key', 'run_traces', ['agent_key'], unique=False)
    op.create_index('idx_run_traces_status', 'run_traces', ['status'], unique=False)
    op.create_index('idx_run_traces_started_at', 'run_traces', ['started_at'], unique=False)


def downgrade():
    op.drop_index('idx_run_traces_started_at', table_name='run_traces')
    op.drop_index('idx_run_traces_status', table_name='run_traces')
    op.drop_index('idx_run_traces_agent_key', table_name='run_traces')
    op.drop_index('idx_run_traces_step_id', table_name='run_traces')
    op.drop_index('idx_run_traces_run_id', table_name='run_traces')
    op.drop_table('run_traces')

