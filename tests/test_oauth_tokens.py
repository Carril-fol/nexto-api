from fastapi_users.db import SQLAlchemyUserDatabase
from sqlalchemy import select
from tracker.auth import manager
from tracker.auth.oauth.models import OAuthAccount
from tracker.users.models import User

EMAIL = "google@example.com"


async def _login(db, token: str):
    auth = manager.AuthManager(SQLAlchemyUserDatabase(db, User, OAuthAccount))
    return await auth.oauth_callback(
        "google",
        token,
        "g-42",
        EMAIL,
        expires_at=9999999999,
        refresh_token="refresh-" + token,
        associate_by_email=True,
        is_verified_by_default=True,
    )


async def test_google_tokens_are_never_stored(make_session_factory):
    Session = await make_session_factory()
    async with Session() as db:
        first = await _login(db, "first")  # creates the user
        again = await _login(db, "second")  # finds it by Google account id
        await db.commit()

        accounts = (await db.execute(select(OAuthAccount))).scalars().all()

    assert first.id == again.id
    assert [(a.account_id, a.access_token, a.refresh_token, a.expires_at) for a in accounts] == [
        ("g-42", None, None, None)
    ]
