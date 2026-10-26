"""oauth table created

Revision ID: 7fb5f29fe873
Revises: f8b0dde9ec00
Create Date: 2026-10-25 17:03:37.644072

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7fb5f29fe873'
down_revision: Union[str, Sequence[str], None] = 'f8b0dde9ec00'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
