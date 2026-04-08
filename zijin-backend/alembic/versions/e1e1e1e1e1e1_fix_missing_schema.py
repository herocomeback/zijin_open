"""fix missing schema

Revision ID: e1e1e1e1e1e1
Revises: d340f3f9532e
Create Date: 2025-11-26 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'e1e1e1e1e1e1'
down_revision = 'd340f3f9532e'
branch_labels = None
depends_on = None

def upgrade():
    # 1. Add visibility column to plans
    # We wrap in a check just in case, although we know it's missing
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    columns = [c['name'] for c in inspector.get_columns('plans')]
    if 'visibility' not in columns:
        op.add_column('plans', sa.Column('visibility', sa.String(length=50), server_default='private', nullable=False))

    # 2. Create site_groups table
    if not inspector.has_table('site_groups'):
        op.create_table(
            'site_groups',
            sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
            sa.Column('name', sa.String(length=255), nullable=False),
            sa.Column('description', sa.Text(), nullable=True),
            sa.Column('shared_constitution', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column('shared_word_lists', sa.ARRAY(sa.UUID()), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.PrimaryKeyConstraint('id')
        )

    # 3. Create site_group_memberships table
    if not inspector.has_table('site_group_memberships'):
        op.create_table(
            'site_group_memberships',
            sa.Column('site_id', sa.UUID(), nullable=False),
            sa.Column('group_id', sa.UUID(), nullable=False),
            sa.Column('role', sa.String(length=50), server_default='member', nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.PrimaryKeyConstraint('site_id', 'group_id')
        )

def downgrade():
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    
    if inspector.has_table('site_group_memberships'):
        op.drop_table('site_group_memberships')
    
    if inspector.has_table('site_groups'):
        op.drop_table('site_groups')
        
    columns = [c['name'] for c in inspector.get_columns('plans')]
    if 'visibility' in columns:
        op.drop_column('plans', 'visibility')

