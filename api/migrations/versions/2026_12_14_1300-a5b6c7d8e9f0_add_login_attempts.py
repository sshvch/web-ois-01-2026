"""add login attempts

Revision ID: a5b6c7d8e9f0
Revises: 7222c5e25ea9
Create Date: 2026-12-14 13:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a5b6c7d8e9f0'
down_revision: Union[str, Sequence[str], None] = '7222c5e25ea9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('login_attempts',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('email', sa.Text(), nullable=False),
    sa.Column('attempted_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('login_attempts_pkey'))
    )
    op.create_index('login_attempts_email_time_idx', 'login_attempts', ['email', 'attempted_at'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('login_attempts_email_time_idx', table_name='login_attempts')
    op.drop_table('login_attempts')
