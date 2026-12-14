"""rename session to sessions

Revision ID: c7d8e9f0a1b2
Revises: 7222c5e25ea9
Create Date: 2026-12-14 14:00:00.000000

Модель AuthSession в этой ветке называется `sessions`, а миграция создавала
таблицу `session`. Переименовываем таблицу, чтобы код и схема совпали.
"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'c7d8e9f0a1b2'
down_revision: Union[str, Sequence[str], None] = '7222c5e25ea9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.rename_table('session', 'sessions')


def downgrade() -> None:
    """Downgrade schema."""
    op.rename_table('sessions', 'session')
