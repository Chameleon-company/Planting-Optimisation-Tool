"""make baseline tree count nullable

Revision ID: b4c6f5f3f3f2
Revises: a3f1c9d27b64
Create Date: 2026-12-01 10:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'b4c6f5f3f3f2'
down_revision: Union[str, Sequence[str], None] = 'a3f1c9d27b64'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Null now means "not recorded" and 0 means "recorded as no trees".
    op.alter_column(
        'farms',
        'baseline_tree_count',
        existing_type=sa.Integer(),
        nullable=True,
        server_default=None,
    )
    # No screen or import has ever set the count, so every existing 0 is the old
    # column default, not a recorded answer. Non-zero values were set on purpose
    # and are kept.
    op.execute("UPDATE farms SET baseline_tree_count = NULL WHERE baseline_tree_count = 0")


def downgrade() -> None:
    op.execute("UPDATE farms SET baseline_tree_count = 0 WHERE baseline_tree_count IS NULL")
    op.alter_column(
        'farms',
        'baseline_tree_count',
        existing_type=sa.Integer(),
        nullable=False,
        server_default=sa.text('0'),
    )
