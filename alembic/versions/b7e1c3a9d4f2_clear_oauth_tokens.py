"""stop storing oauth tokens

Revision ID: b7e1c3a9d4f2
Revises: a4d2b8f6c1e3
Create Date: 2026-12-08

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b7e1c3a9d4f2"
down_revision: str | Sequence[str] | None = "a4d2b8f6c1e3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Logins stopped storing Google's tokens (AuthManager.oauth_callback): access_token becomes
# nullable and the old ones are wiped. account_id stays: it's what logins look users up by.
# Dropping NOT NULL twice is a no-op, so this is safe where it was already done by hand.
def upgrade() -> None:
    op.alter_column("oauth_account", "access_token", existing_type=sa.String(1024), nullable=True)
    op.execute(
        "UPDATE oauth_account SET access_token = NULL, refresh_token = NULL, expires_at = NULL"
    )


# The wiped tokens can't come back; "" only satisfies NOT NULL again
def downgrade() -> None:
    op.execute("UPDATE oauth_account SET access_token = '' WHERE access_token IS NULL")
    op.alter_column("oauth_account", "access_token", existing_type=sa.String(1024), nullable=False)
