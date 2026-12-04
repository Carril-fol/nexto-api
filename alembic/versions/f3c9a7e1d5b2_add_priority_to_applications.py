"""add priority to applications

Revision ID: f3c9a7e1d5b2
Revises: e7a3c5d9b1f2
Create Date: 2026-12-04

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f3c9a7e1d5b2"
down_revision: str | Sequence[str] | None = "e7a3c5d9b1f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Nullable, so existing rows need no backfill. Non-native enum: a VARCHAR with the member name.
def upgrade() -> None:
    op.add_column("applications", sa.Column("priority", sa.String(20), nullable=True))


def downgrade() -> None:
    op.drop_column("applications", "priority")
