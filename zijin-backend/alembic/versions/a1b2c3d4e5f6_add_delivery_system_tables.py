"""add delivery system tables

Revision ID: a1b2c3d4e5f6
Revises: 55f5dd142470
Create Date: 2025-01-28 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'a1b2c3d4e5f6'
down_revision = '55f5dd142470'
branch_labels = None
depends_on = None


def upgrade():
    # Add delivery_targets to sites
    op.add_column('sites', sa.Column('delivery_targets', postgresql.JSONB, nullable=True))
    
    # Add delivery_status to artifacts
    op.add_column('artifacts', sa.Column('delivery_status', sa.String(length=32), nullable=False, server_default='pending'))
    
    # Create delivery_tasks table
    op.create_table(
        'delivery_tasks',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('artifact_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('site_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('target_type', sa.String(length=32), nullable=False),
        sa.Column('target_config', postgresql.JSONB, nullable=False),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='pending'),
        sa.Column('priority', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('scheduled_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('locked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('locked_by', sa.String(length=128), nullable=True),
        sa.Column('attempt', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('max_attempts', sa.Integer(), nullable=False, server_default=sa.text('3')),
        sa.Column('next_retry_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('result', postgresql.JSONB, nullable=True),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    )
    
    # Create indexes
    op.create_index('idx_delivery_tasks_artifact', 'delivery_tasks', ['artifact_id'])
    op.create_index('idx_delivery_tasks_site', 'delivery_tasks', ['site_id'])
    op.create_index('idx_delivery_tasks_status', 'delivery_tasks', ['status'])
    op.create_index('idx_delivery_tasks_scheduled', 'delivery_tasks', ['scheduled_at'])


def downgrade():
    # Drop indexes
    op.drop_index('idx_delivery_tasks_scheduled', 'delivery_tasks')
    op.drop_index('idx_delivery_tasks_status', 'delivery_tasks')
    op.drop_index('idx_delivery_tasks_site', 'delivery_tasks')
    op.drop_index('idx_delivery_tasks_artifact', 'delivery_tasks')
    
    # Drop delivery_tasks table
    op.drop_table('delivery_tasks')
    
    # Remove delivery_status from artifacts
    op.drop_column('artifacts', 'delivery_status')
    
    # Remove delivery_targets from sites
    op.drop_column('sites', 'delivery_targets')

