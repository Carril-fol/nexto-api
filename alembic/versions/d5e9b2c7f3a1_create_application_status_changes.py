"""create application_status_changes

Revision ID: d5e9b2c7f3a1
Revises: c4d8a1f6e2b9
Create Date: 2026-12-03

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d5e9b2c7f3a1"
down_revision: str | Sequence[str] | None = "c4d8a1f6e2b9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "application_status_changes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "application_id",
            sa.Uuid(),
            sa.ForeignKey(
                "applications.id",
                name="fk_application_status_changes_application_id_applications",
                ondelete="CASCADE",
            ),
            nullable=False,
        ),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column(
            "changed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index(
        "ix_application_status_changes_application_id",
        "application_status_changes",
        ["application_id"],
    )
    # Past changes were never stored: seed each application with its current status, dated at
    # its last update (for an application that was never edited that is its creation date)
    op.execute(
        """
        INSERT INTO application_status_changes (id, application_id, status, changed_at)
        SELECT gen_random_uuid(), id, status, updated_at
        FROM applications
        WHERE status != 'DELETED'  -- non-native enum: stores member names
        """
    )


def downgrade() -> None:
    op.drop_index(
        "ix_application_status_changes_application_id", table_name="application_status_changes"
    )
    op.drop_table("application_status_changes")
