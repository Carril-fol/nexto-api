"""enum columns as lowercase text, lowercase emails

Revision ID: c5f8a2d6e9b1
Revises: b7e1c3a9d4f2
Create Date: 2026-12-08

"""

from collections.abc import Sequence

from alembic import op

revision: str = "c5f8a2d6e9b1"
down_revision: str | Sequence[str] | None = "b7e1c3a9d4f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = [
    ("applications", "status"),
    ("applications", "modality"),
    ("applications", "priority"),
    ("application_status_changes", "status"),
    ("interviews", "status"),
]

# Postgres enum types that may have been created by hand
ENUM_TYPES = [
    "applications_status",
    "application_status",
    "application_modality",
    "application_priority",
    "interview_status",
]


# The columns hold the enum's value ("applied"); the API validates which values are allowed.
# They were VARCHAR with the member names ("APPLIED") or, where changed by hand, Postgres enums
# with the values: lower(col::text) turns either into the value.
def upgrade() -> None:
    for table, column in COLUMNS:
        op.execute(
            f"ALTER TABLE {table} ALTER COLUMN {column} TYPE VARCHAR(20) "
            f"USING lower({column}::text)"
        )
    for type_name in ENUM_TYPES:
        op.execute(f"DROP TYPE IF EXISTS {type_name}")

    # Lookups already ignore case; storing lowercase keeps one spelling per address
    op.execute("UPDATE users SET email = lower(email) WHERE email <> lower(email)")
    op.execute(
        "UPDATE oauth_account SET account_email = lower(account_email) "
        "WHERE account_email <> lower(account_email)"
    )


# Back to the member names. Emails stay lowercase: the original casing is gone, and lookups
# ignore it anyway.
def downgrade() -> None:
    for table, column in COLUMNS:
        op.execute(f"UPDATE {table} SET {column} = upper({column})")
