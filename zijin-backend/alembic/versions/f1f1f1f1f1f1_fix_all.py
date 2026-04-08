"""fix all missing tables

Revision ID: f1f1f1f1f1f1
Revises: e1e1e1e1e1e1
Create Date: 2025-11-26 18:30:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'f1f1f1f1f1f1'
down_revision = 'e1e1e1e1e1e1'
branch_labels = None
depends_on = None

def upgrade():
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    tables = inspector.get_table_names()

    # 1. Approvals
    if 'approvals' not in tables:
        op.create_table(
            'approvals',
            sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
            sa.Column('run_id', postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column('step_id', sa.String(length=100), nullable=False),
            sa.Column('title', sa.String(length=255)),
            sa.Column('description', sa.Text()),
            sa.Column('content_snapshot', postgresql.JSONB(astext_type=sa.Text())),
            sa.Column('status', sa.String(length=50), server_default='pending', nullable=False),
            sa.Column('reviewers', sa.ARRAY(sa.String())),
            sa.Column('reviewed_by', sa.String(length=255)),
            sa.Column('reviewed_at', sa.DateTime(timezone=True)),
            sa.Column('comment', sa.Text()),
            sa.Column('rejection_reason', sa.Text()),
            sa.Column('revision_instructions', sa.Text()),
            sa.Column('timeout_at', sa.DateTime(timezone=True)),
            sa.Column('timeout_action', sa.String(length=50)),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False)
        )
        op.create_index('idx_approvals_run', 'approvals', ['run_id'])
        op.create_index('idx_approvals_status', 'approvals', ['status'])

    # 2. Scheduler Jobs Columns
    if 'scheduler_jobs' in tables:
        cols = [c['name'] for c in inspector.get_columns('scheduler_jobs')]
        if 'trigger_type' not in cols:
            op.add_column('scheduler_jobs', sa.Column('trigger_type', sa.String(length=50), server_default='cron', nullable=False))
        if 'dependency_config' not in cols:
            op.add_column('scheduler_jobs', sa.Column('dependency_config', postgresql.JSONB(astext_type=sa.Text())))
        if 'priority' not in cols:
            op.add_column('scheduler_jobs', sa.Column('priority', sa.Integer(), server_default=sa.text("5"), nullable=False))
        if 'cron' not in cols:
            op.add_column('scheduler_jobs', sa.Column('cron', sa.String(length=100)))

    # 3. Compliance Reports
    if 'compliance_reports' not in tables:
        op.create_table(
            'compliance_reports',
            sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
            sa.Column('run_id', postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column('site_id', postgresql.UUID(as_uuid=True)),
            sa.Column('plan_id', postgresql.UUID(as_uuid=True)),
            sa.Column('artifact_id', postgresql.UUID(as_uuid=True)),
            sa.Column('is_compliant', sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column('violations', postgresql.JSONB(astext_type=sa.Text())),
            sa.Column('risk_score', sa.Float()),
            sa.Column('checker_version', sa.String(length=50)),
            sa.Column('summary', sa.Text()),
            sa.Column('checked_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False)
        )
        op.create_index('idx_compliance_reports_run_id', 'compliance_reports', ['run_id'])
        op.create_index('idx_compliance_reports_site_id', 'compliance_reports', ['site_id'])

    # 4. Sensitive Word Lists
    if 'sensitive_word_lists' not in tables:
        op.create_table(
            'sensitive_word_lists',
            sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
            sa.Column('site_id', postgresql.UUID(as_uuid=True)),
            sa.Column('name', sa.String(length=255), nullable=False),
            sa.Column('description', sa.Text()),
            sa.Column('category', sa.String(length=100), server_default='general', nullable=False),
            sa.Column('action', sa.String(length=50), server_default='warn', nullable=False),
            sa.Column('replacement', sa.String(length=255)),
            sa.Column('words', sa.ARRAY(sa.String()), server_default=sa.text("ARRAY[]::text[]"), nullable=False),
            sa.Column('regex_patterns', sa.ARRAY(sa.String()), server_default=sa.text("ARRAY[]::text[]"), nullable=False),
            sa.Column('status', sa.String(length=50), server_default='active', nullable=False),
            sa.Column('meta', postgresql.JSONB(astext_type=sa.Text())),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False)
        )

    # 5. Sensitive Words
    if 'sensitive_words' not in tables:
        op.create_table(
            'sensitive_words',
            sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
            sa.Column('word', sa.String(length=255), nullable=False),
            sa.Column('category', sa.String(length=100), server_default='general', nullable=False),
            sa.Column('level', sa.String(length=50), server_default='warn', nullable=False),
            sa.Column('created_by', sa.String(length=255)),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.UniqueConstraint('word', name='uq_sensitive_word')
        )

    # 6. Knowledge Bases
    if 'knowledge_bases' not in tables:
        op.create_table(
            'knowledge_bases',
            sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
            sa.Column('name', sa.String(length=255), nullable=False),
            sa.Column('description', sa.Text()),
            sa.Column('embedding_model', sa.String(length=100), server_default='text-embedding-3-small', nullable=False),
            sa.Column('chunk_size', sa.Integer(), default=1000),
            sa.Column('chunk_overlap', sa.Integer(), default=200),
            sa.Column('collection_name', sa.String(length=100), nullable=False),
            sa.Column('site_id', postgresql.UUID(as_uuid=True)),
            sa.Column('status', sa.String(length=50), server_default='active', nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False)
        )

    # 7. Knowledge Documents
    if 'knowledge_documents' not in tables:
        op.create_table(
            'knowledge_documents',
            sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
            sa.Column('knowledge_base_id', postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column('title', sa.String(length=255), nullable=False),
            sa.Column('status', sa.String(length=50), default='pending'),
            sa.Column('source_type', sa.String(length=50), nullable=False),
            sa.Column('source_uri', sa.String(length=1024)),
            sa.Column('content', sa.Text()),
            sa.Column('error_message', sa.Text()),
            sa.Column('chroma_id', sa.String(length=255)),
            sa.Column('chunk_index', sa.Integer()),
            sa.Column('meta', postgresql.JSONB(astext_type=sa.Text())),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False)
        )

    # 8. Content Performances
    if 'content_performances' not in tables:
        op.create_table(
            'content_performances',
            sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
            sa.Column('artifact_id', postgresql.UUID(as_uuid=True)),
            sa.Column('run_id', postgresql.UUID(as_uuid=True)),
            sa.Column('site_id', postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column('url', sa.String(length=1024), nullable=False),
            sa.Column('period_start', sa.DateTime(timezone=True)),
            sa.Column('period_end', sa.DateTime(timezone=True)),
            sa.Column('pv', sa.Integer(), default=0),
            sa.Column('uv', sa.Integer(), default=0),
            sa.Column('avg_time_on_page', sa.Float(), default=0.0),
            sa.Column('bounce_rate', sa.Float(), default=0.0),
            sa.Column('conversion_rate', sa.Float(), default=0.0),
            sa.Column('shares', sa.Integer(), default=0),
            sa.Column('comments', sa.Integer(), default=0),
            sa.Column('performance_score', sa.Float()),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False)
        )

    # 9. Assets
    if 'assets' not in tables:
        op.create_table(
            'assets',
            sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
            sa.Column('name', sa.String(length=255), nullable=False),
            sa.Column('asset_type', sa.String(length=50), nullable=False),
            sa.Column('storage_path', sa.String(length=1024), nullable=False),
            sa.Column('url', sa.String(length=1024)),
            sa.Column('file_size', sa.BigInteger()),
            sa.Column('mime_type', sa.String(length=100)),
            sa.Column('tags', sa.ARRAY(sa.String())),
            sa.Column('meta', postgresql.JSONB(astext_type=sa.Text())),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False)
        )

    # 10. Content Templates
    if 'content_templates' not in tables:
        op.create_table(
            'content_templates',
            sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
            sa.Column('name', sa.String(length=255), nullable=False),
            sa.Column('description', sa.Text()),
            sa.Column('template_type', sa.String(length=50), nullable=False),
            sa.Column('content', sa.Text(), nullable=False),
            sa.Column('variables', postgresql.JSONB(astext_type=sa.Text())),
            sa.Column('created_by', sa.String(length=255)),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False)
        )

def downgrade():
    """
    修复迁移通常不需要回滚。
    
    此迁移用于修复数据库中缺失的表和列，属于一次性修复操作。
    如果需要回滚，应该通过创建新的迁移来恢复变更，而不是使用 downgrade。
    """
    pass

