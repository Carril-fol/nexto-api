"""create interviews table

Revision ID: e7a3c5d9b1f2
Revises: d5e9b2c7f3a1
Create Date: 2026-12-04

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e7a3c5d9b1f2"
down_revision: str | Sequence[str] | None = "d5e9b2c7f3a1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "interviews",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "application_id",
            sa.Uuid(),
            sa.ForeignKey(
                "applications.id",
                name="fk_interviews_application_id_applications",
                ondelete="CASCADE",
            ),
            nullable=False,
        ),
        # Non-native enum, like applications.status: stores the member names
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_interviews_application_id", "interviews", ["application_id"])


def downgrade() -> None:
    op.drop_index("ix_interviews_application_id", table_name="interviews")
    op.drop_table("interviews")
