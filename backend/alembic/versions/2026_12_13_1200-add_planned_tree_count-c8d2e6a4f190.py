"""add planned tree count

Revision ID: c8d2e6a4f190
Revises: 64f08cf2ae73
Create Date: 2026-12-13 12:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'c8d2e6a4f190'
down_revision: Union[str, Sequence[str], None] = '64f08cf2ae73'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Trees the farmer plans to plant this season. Null means not recorded, so
    # existing farms start empty and the species mix (#634) uses capacity instead.
    op.add_column('farms', sa.Column('planned_tree_count', sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column('farms', 'planned_tree_count')
