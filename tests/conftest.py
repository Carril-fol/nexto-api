import os

# Fake config, set before any `tracker` import builds Settings. Assigned (not setdefault) so
# neither .env nor the shell can point the tests at the real database, bucket or SMTP.
FAKE_ENV = {
    "ENV": "development",
    "JWT_SECRET": "test",
    "RESET_PASSWORD_SECRET": "test",
    "VERIFY_SECRET": "test",
    "OAUTH_STATE_SECRET": "test",
    "DATABASE_URL": "postgresql+asyncpg://test:test@127.0.0.1:1/test",
    "FRONTEND_URL": "http://localhost:3000",
    "COOKIE_SECURE": "false",
    "MAIL_USERNAME": "test",
    "MAIL_PASSWORD": "test",
    "MAIL_FROM": "test@example.com",
    "MAIL_SERVER": "127.0.0.1",
    "MAIL_PORT": "1",
    "MAIL_STARTTLS": "false",
    "MAIL_SSL_TLS": "false",
    "GOOGLE_CLIENT_ID": "test",
    "GOOGLE_CLIENT_SECRET": "test",
    "GOOGLE_REDIRECT_URL": "http://localhost:3000/callback",
    "AWS_ENDPOINT_URL_S3": "http://127.0.0.1:1",
    "AWS_ACCESS_KEY_ID": "test",
    "AWS_SECRET_ACCESS_KEY": "test",
    "AWS_REGION": "us-east-1",
    "S3_BUCKET": "test",
}
os.environ.update(FAKE_ENV)

from datetime import UTC, datetime, timedelta  # noqa: E402

import pytest  # noqa: E402
from sqlalchemy import event  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402
from tracker.applications.models import Application  # noqa: E402, F401  (registers the table)
from tracker.curriculums import cleanup  # noqa: E402
from tracker.shared.core.database import Base  # noqa: E402
from tracker.shared.infrastructure import storage  # noqa: E402

OLD = datetime.now(UTC) - timedelta(days=1)


@pytest.fixture
async def make_session_factory():
    """In-memory SQLite. `foreign_keys=True` enforces FKs, but only use it with users and
    oauth_account: in SQLite fastapi-users' GUID and SQLAlchemy's Uuid store ids differently, so
    curriculums/applications FKs never match (in Postgres both are native uuid)."""
    engines = []

    async def factory(foreign_keys: bool = False):
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        if foreign_keys:
            pragma = "PRAGMA foreign_keys=ON"
            event.listen(engine.sync_engine, "connect", lambda conn, _: conn.execute(pragma))
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        engines.append(engine)
        return async_sessionmaker(engine, expire_on_commit=False)

    yield factory
    for engine in engines:
        await engine.dispose()


@pytest.fixture
def bucket(monkeypatch):
    """Fake bucket: {key: last_modified}. Replaces every network call to S3."""
    files: dict = {}

    async def list_files(prefix: str = ""):
        return [{"Key": k, "LastModified": v} for k, v in files.items() if k.startswith(prefix)]

    async def delete_file(key: str):
        files.pop(key)

    for module in (storage, cleanup):
        monkeypatch.setattr(module, "list_files", list_files)
        monkeypatch.setattr(module, "delete_file", delete_file)
    return files
