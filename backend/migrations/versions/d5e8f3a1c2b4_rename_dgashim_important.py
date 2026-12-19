"""rename dgashim → important

Revision ID: d5e8f3a1c2b4
Revises: c41d7e2a9b10
Create Date: 2026-12-20 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'd5e8f3a1c2b4'
down_revision: Union[str, Sequence[str], None] = 'c41d7e2a9b10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.rename_table('dgashim', 'important')


def downgrade() -> None:
    op.rename_table('important', 'dgashim')
