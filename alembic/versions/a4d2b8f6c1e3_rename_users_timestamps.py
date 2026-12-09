"""rename users timestamps to created_at/updated_at

Revision ID: a4d2b8f6c1e3
Revises: f3c9a7e1d5b2
Create Date: 2026-12-08

"""

from collections.abc import Sequence

from alembic import op

revision: str = "a4d2b8f6c1e3"
down_revision: str | Sequence[str] | None = "f3c9a7e1d5b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Same names as every other table. A rename keeps the data and needs no backfill.
def upgrade() -> None:
    op.alter_column("users", "date_created", new_column_name="created_at")
    op.alter_column("users", "date_updated", new_column_name="updated_at")


def downgrade() -> None:
    op.alter_column("users", "created_at", new_column_name="date_created")
    op.alter_column("users", "updated_at", new_column_name="date_updated")
