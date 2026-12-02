from typing import Annotated

import pytest
from conftest import OLD
from fastapi import Depends
from fastapi_users.db import SQLAlchemyUserDatabase
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from tracker.auth.dependencies import get_current_user_token
from tracker.auth.manager import AuthManager
from tracker.auth.oauth.models import OAuthAccount
from tracker.curriculums.models import Curriculum
from tracker.shared.core.database import get_async_db
from tracker.shared.infrastructure import storage
from tracker.users.models import User

from app.app import app


async def add_user(db: AsyncSession, email: str, bucket: dict) -> User:
    user = User(email=email, hashed_password="x", is_verified=True)
    db.add(user)
    await db.flush()
    db.add(Curriculum(file_key=f"{user.id}/cv.pdf", name="cv", user_id=user.id))
    bucket[f"{user.id}/cv.pdf"] = OLD
    bucket[f"{user.id}/orphan.pdf"] = OLD
    return user


async def load_user(db: AsyncSession, email: str) -> User:
    return (await db.execute(select(User).where(User.email == email))).unique().scalar_one()


async def count(db: AsyncSession, model) -> int:
    return await db.scalar(select(func.count()).select_from(model))


async def test_delete_user_removes_only_their_bucket_files(make_session_factory, bucket):
    Session = await make_session_factory()
    async with Session() as db:
        await add_user(db, "gone@example.com", bucket)
        kept = await add_user(db, "kept@example.com", bucket)
        await db.commit()

    async with Session() as db:
        user = await load_user(db, "gone@example.com")
        await AuthManager(SQLAlchemyUserDatabase(db, User, OAuthAccount)).delete(user)
        assert await count(db, User) == 1

    assert set(bucket) == {f"{kept.id}/cv.pdf", f"{kept.id}/orphan.pdf"}


async def test_delete_google_user_cascades_oauth_account(make_session_factory, bucket):
    # Regression: the ORM used to set oauth_account.user_id = NULL first -> IntegrityError
    Session = await make_session_factory(foreign_keys=True)
    async with Session() as db:
        user = User(email="google@example.com", hashed_password="x", is_verified=True)
        db.add(user)
        await db.flush()
        db.add(
            OAuthAccount(
                user_id=user.id,
                oauth_name="google",
                access_token="t",
                account_id="1",
                account_email="google@example.com",
            )
        )
        await db.commit()

    async with Session() as db:
        user = await load_user(db, "google@example.com")
        assert user.oauth_accounts  # loaded, which is what triggered the bad UPDATE
        await AuthManager(SQLAlchemyUserDatabase(db, User, OAuthAccount)).delete(user)
        assert await count(db, User) == 0
        assert await count(db, OAuthAccount) == 0


async def test_bucket_failure_does_not_undo_user_deletion(
    make_session_factory, bucket, monkeypatch
):
    Session = await make_session_factory()
    async with Session() as db:
        await add_user(db, "gone@example.com", bucket)
        await db.commit()

    async def broken_list_files(prefix: str = ""):
        raise ConnectionError("bucket down")

    monkeypatch.setattr(storage, "list_files", broken_list_files)
    async with Session() as db:
        user = await load_user(db, "gone@example.com")
        await AuthManager(SQLAlchemyUserDatabase(db, User, OAuthAccount)).delete(user)
        assert await count(db, User) == 0

    assert len(bucket) == 2  # left for the cleanup job


async def test_empty_prefix_never_deletes_the_whole_bucket(bucket):
    bucket["someone/cv.pdf"] = OLD
    with pytest.raises(ValueError):
        await storage.delete_files_with_prefix("")
    assert bucket


async def test_delete_me_endpoint(make_session_factory, bucket):
    Session = await make_session_factory()
    async with Session() as db:
        await add_user(db, "me@example.com", bucket)
        await db.commit()

    async def test_db():
        async with Session() as session:
            yield session
            await session.commit()

    async def logged_in(db: Annotated[AsyncSession, Depends(get_async_db)]):
        return await load_user(db, "me@example.com"), "token"

    app.dependency_overrides = {get_async_db: test_db, get_current_user_token: logged_in}
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            response = await c.delete("/users/api/v1/me")
    finally:
        app.dependency_overrides = {}

    assert response.status_code == 204
    assert 'tracker_auth=""' in response.headers["set-cookie"]  # session cookie cleared
    async with Session() as db:
        assert await count(db, User) == 0
    assert bucket == {}
