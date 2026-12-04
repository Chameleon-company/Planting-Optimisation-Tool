"""add approval requests

Revision ID: b7e2d4a91c35
Revises: b4c6f5f3f3f2
Create Date: 2026-12-01 13:30:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'b7e2d4a91c35'
down_revision: Union[str, Sequence[str], None] = 'b4c6f5f3f3f2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'approval_requests',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('action', sa.String(length=50), nullable=False),
        sa.Column('target_user_id', sa.Integer(), nullable=False),
        sa.Column('target_role', sa.String(length=50), nullable=True),
        sa.Column('requested_by_id', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=20), server_default='pending', nullable=False),
        sa.Column('decided_by_id', sa.Integer(), nullable=True),
        sa.Column('is_bypass', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['target_user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['requested_by_id'], ['users.id']),
        sa.ForeignKeyConstraint(['decided_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    # At most one pending request per target user. Decided requests do not count.
    op.create_index(
        'uq_approval_requests_one_pending_per_target',
        'approval_requests',
        ['target_user_id'],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_index(
        'uq_approval_requests_one_pending_per_target',
        table_name='approval_requests',
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.drop_table('approval_requests')