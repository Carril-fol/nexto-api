"""add salary, modality, source and recruiter to applications

Revision ID: c4d8a1f6e2b9
Revises: b7e2f4a1c9d3
Create Date: 2026-12-02

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c4d8a1f6e2b9"
down_revision: str | Sequence[str] | None = "b7e2f4a1c9d3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# All nullable: existing rows don't need a backfill. modality is a non-native enum (VARCHAR).
COLUMNS = {"salary": 100, "modality": 20, "source": 100, "recruiter": 200}


def upgrade() -> None:
    for name, length in COLUMNS.items():
        op.add_column("applications", sa.Column(name, sa.String(length), nullable=True))


def downgrade() -> None:
    for name in COLUMNS:
        op.drop_column("applications", name)
