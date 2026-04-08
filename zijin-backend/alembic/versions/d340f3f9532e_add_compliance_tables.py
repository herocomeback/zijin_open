"""add compliance tables

Revision ID: d340f3f9532e
Revises: b9d69c5ed741
Create Date: 2025-11-25 15:12:45.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = 'd340f3f9532e'
down_revision = '61b5d5e610d8'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sensitive_word_lists',
        sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('site_id', sa.UUID(), nullable=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('category', sa.String(length=100), server_default='general', nullable=False),
        sa.Column('action', sa.String(length=50), server_default='warn', nullable=False),
        sa.Column('replacement', sa.String(length=255), nullable=True),
        sa.Column('words', sa.ARRAY(sa.String()), server_default=sa.text('ARRAY[]::text[]'), nullable=False),
        sa.Column('regex_patterns', sa.ARRAY(sa.String()), server_default=sa.text('ARRAY[]::text[]'), nullable=False),
        sa.Column('status', sa.String(length=50), server_default='active', nullable=False),
        sa.Column('meta', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_sensitive_word_lists_site', 'sensitive_word_lists', ['site_id'], unique=False)
    op.create_index('idx_sensitive_word_lists_status', 'sensitive_word_lists', ['status'], unique=False)

    op.create_table(
        'compliance_reports',
        sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('run_id', sa.UUID(), nullable=False),
        sa.Column('site_id', sa.UUID(), nullable=True),
        sa.Column('plan_id', sa.UUID(), nullable=True),
        sa.Column('artifact_id', sa.UUID(), nullable=True),
        sa.Column('is_compliant', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('violations', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('risk_score', sa.Float(), nullable=True),
        sa.Column('checker_version', sa.String(length=50), nullable=True),
        sa.Column('summary', sa.Text(), nullable=True),
        sa.Column('checked_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_compliance_reports_run_id', 'compliance_reports', ['run_id'], unique=False)
    op.create_index('idx_compliance_reports_site_id', 'compliance_reports', ['site_id'], unique=False)
    op.create_index('idx_compliance_reports_plan_id', 'compliance_reports', ['plan_id'], unique=False)


def downgrade():
    op.drop_index('idx_compliance_reports_plan_id', table_name='compliance_reports')
    op.drop_index('idx_compliance_reports_site_id', table_name='compliance_reports')
    op.drop_index('idx_compliance_reports_run_id', table_name='compliance_reports')
    op.drop_table('compliance_reports')
    op.drop_index('idx_sensitive_word_lists_status', table_name='sensitive_word_lists')
    op.drop_index('idx_sensitive_word_lists_site', table_name='sensitive_word_lists')
    op.drop_table('sensitive_word_lists')
