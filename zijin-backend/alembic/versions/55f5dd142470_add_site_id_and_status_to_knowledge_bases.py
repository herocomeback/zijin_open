"""add site_id and status to knowledge_bases

Revision ID: 55f5dd142470
Revises: 121e3f0cbddd
Create Date: 2025-11-27 17:13:50.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '55f5dd142470'
down_revision = '121e3f0cbddd'
branch_labels = None
depends_on = None


def upgrade():
    # Add site_id column to knowledge_bases
    op.add_column('knowledge_bases', sa.Column('site_id', postgresql.UUID(as_uuid=True), nullable=True))
    
    # Add status column to knowledge_bases
    op.add_column('knowledge_bases', sa.Column('status', sa.String(length=50), nullable=False, server_default='active'))


def downgrade():
    # Remove status column
    op.drop_column('knowledge_bases', 'status')
    
    # Remove site_id column
    op.drop_column('knowledge_bases', 'site_id')

