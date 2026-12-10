import os

# Fake config, set before any `tracker` import builds Settings. Assigned (not setdefault) so
# neither .env nor the shell can point the tests at the real database, bucket or SMTP.
FAKE_ENV = {
    "ENV": "development",
    "JWT_SECRET": "test-secret-long-enough-for-hs256-keys",
    "RESET_PASSWORD_SECRET": "test-reset-secret-long-enough-for-hs256",
    "VERIFY_SECRET": "test-verify-secret-long-enough-for-hs256",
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

from contextlib import asynccontextmanager  # noqa: E402
from datetime import UTC, datetime, timedelta  # noqa: E402
from typing import Annotated  # noqa: E402

import pytest  # noqa: E402
from fastapi import Depends  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import event, select  # noqa: E402
from sqlalchemy.ext.asyncio import (  # noqa: E402
    AsyncSession,  # noqa: E402
    async_sessionmaker,
    create_async_engine,
)
from tracker.applications.models import Application  # noqa: E402, F401  (registers the table)
from tracker.auth import manager  # noqa: E402
from tracker.auth.dependencies import current_verified_user, get_current_user_token  # noqa: E402
from tracker.curriculums import cleanup  # noqa: E402
from tracker.shared.core.database import Base, get_async_db  # noqa: E402
from tracker.shared.infrastructure import storage  # noqa: E402
from tracker.users.models import User  # noqa: E402

from app.app import app  # noqa: E402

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


@pytest.fixture
def client_as():
    """`async with client_as(Session, email) as client`: API client logged in as that user,
    with the app's DB pointed at the test session factory."""

    @asynccontextmanager
    async def factory(Session, email: str):
        async def test_db():
            async with Session() as session:
                yield session
                await session.commit()

        async def logged_in(db: Annotated[AsyncSession, Depends(get_async_db)]):
            stmt = select(User).where(User.email == email)
            return (await db.execute(stmt)).unique().scalar_one()

        async def logged_in_token(user: Annotated[User, Depends(logged_in)]):
            return user, "token"

        app.dependency_overrides = {
            get_async_db: test_db,
            current_verified_user: logged_in,
            get_current_user_token: logged_in_token,
        }
        try:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                yield client
        finally:
            app.dependency_overrides = {}

    return factory


@pytest.fixture(autouse=True)
def google_names(monkeypatch):
    """No test reaches Google. Google login gets its names from here: no name by default; set
    `.value` to a (first, last) tuple, or to an exception to make Google fail."""

    class FakeGoogle:
        value: tuple | Exception = (None, None)

    async def fake(access_token):
        if isinstance(FakeGoogle.value, Exception):
            raise FakeGoogle.value
        return FakeGoogle.value

    monkeypatch.setattr(manager, "get_google_names", fake)
    return FakeGoogle
