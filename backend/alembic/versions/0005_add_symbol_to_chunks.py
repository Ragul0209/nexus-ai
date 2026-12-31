"""add symbol to chunks

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-31 21:42:27.958642
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0005'
down_revision: str | None = '0004'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('chunks', sa.Column('symbol', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('chunks', 'symbol')
