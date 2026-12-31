"""create retrieval logs

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-31 22:46:23.977245
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0007'
down_revision: str | None = '0006'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('retrieval_logs',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('workspace_id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('query', sa.Text(), nullable=False),
    sa.Column('retrieval_method', sa.String(length=10), nullable=False),
    sa.Column('retrieved_chunk_ids', sa.ARRAY(sa.Uuid()), nullable=False),
    sa.Column('latency_ms', sa.Float(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_retrieval_logs_user_id_users'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], name=op.f('fk_retrieval_logs_workspace_id_workspaces'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_retrieval_logs'))
    )
    op.create_index(op.f('ix_retrieval_logs_user_id'), 'retrieval_logs', ['user_id'], unique=False)
    op.create_index('ix_retrieval_logs_workspace_id_user_id_created_at', 'retrieval_logs', ['workspace_id', 'user_id', 'created_at'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_retrieval_logs_workspace_id_user_id_created_at', table_name='retrieval_logs')
    op.drop_index(op.f('ix_retrieval_logs_user_id'), table_name='retrieval_logs')
    op.drop_table('retrieval_logs')
