"""Add priority field to scheduler_jobs

Revision ID: 61b5d5e610d8
Revises: 41d7b9e0c9ed
Create Date: 2025-12-12 10:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "61b5d5e610d8"
down_revision: Union[str, None] = "41d7b9e0c9ed"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "scheduler_jobs",
        sa.Column("priority", sa.Integer(), nullable=False, server_default=sa.text("5")),
    )
    op.execute("UPDATE scheduler_jobs SET priority = 5 WHERE priority IS NULL")
    op.alter_column("scheduler_jobs", "priority", server_default=sa.text("5"))


def downgrade() -> None:
    op.drop_column("scheduler_jobs", "priority")
