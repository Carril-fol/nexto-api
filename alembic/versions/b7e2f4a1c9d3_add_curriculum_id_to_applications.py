"""add curriculum_id to applications

Revision ID: b7e2f4a1c9d3
Revises: a3c1d7e9b2f4
Create Date: 2026-12-01 00:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7e2f4a1c9d3"
down_revision: str | Sequence[str] | None = "a3c1d7e9b2f4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("applications", sa.Column("curriculum_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_applications_curriculum_id_curriculums",
        "applications",
        "curriculums",
        ["curriculum_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_applications_curriculum_id", "applications", ["curriculum_id"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_applications_curriculum_id", table_name="applications")
    op.drop_constraint(
        "fk_applications_curriculum_id_curriculums", "applications", type_="foreignkey"
    )
    op.drop_column("applications", "curriculum_id")
