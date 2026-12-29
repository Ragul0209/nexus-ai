"""create vector deletions

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-29 21:55:32.292157
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0004'
down_revision: str | None = '0003'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('vector_deletions',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('workspace_id', sa.Uuid(), nullable=False),
    sa.Column('document_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_vector_deletions'))
    )

    # Older versions have no chunks, so they must not wait for indexing.
    op.execute("""
        UPDATE document_versions AS old SET status = 'replaced'
        WHERE EXISTS (
            SELECT 1 FROM document_versions AS newer
            WHERE newer.document_id = old.document_id
            AND newer.version_number > old.version_number
        )
    """)


def downgrade() -> None:
    # The older app knew only this status. Vectors stay in Qdrant.
    op.execute("UPDATE document_versions SET status = 'chunked' WHERE status != 'extracted'")
    op.drop_table('vector_deletions')
