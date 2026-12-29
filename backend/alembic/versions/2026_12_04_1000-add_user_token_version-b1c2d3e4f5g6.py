"""add token version to track access token invalidation

Revision ID: b1c2d3e4f5g6
Revises: b7e2d4a91c35
Create Date: 2026-12-04 10:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = 'b1c2d3e4f5g6'
down_revision: Union[str, Sequence[str], None] = 'b7e2d4a91c35'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'users',
        sa.Column('token_version', sa.Integer(), server_default='0', nullable=False),
    )


def downgrade() -> None:
    op.drop_column('users', 'token_version')
