from fastapi_users.db import SQLAlchemyUserDatabase
from fastapi_users.jwt import generate_jwt
from tracker.auth.backend import get_jwt_strategy
from tracker.auth.manager import AuthManager
from tracker.auth.oauth.models import OAuthAccount
from tracker.users.models import User


async def test_password_change_invalidates_old_tokens(make_session_factory):
    Session = await make_session_factory()
    strategy = get_jwt_strategy()
    async with Session() as db:
        user = User(email="me@example.com", hashed_password="old-hash", is_verified=True)
        db.add(user)
        await db.commit()
        manager = AuthManager(SQLAlchemyUserDatabase(db, User, OAuthAccount))

        token = await strategy.write_token(user)
        assert (await strategy.read_token(token, manager)).id == user.id

        # Without the fingerprint claim (issued before this check): rejected
        legacy = generate_jwt(
            {"sub": str(user.id), "aud": strategy.token_audience}, strategy.encode_key, 60
        )
        assert await strategy.read_token(legacy, manager) is None

        user.hashed_password = "new-hash"
        await db.commit()
        assert await strategy.read_token(token, manager) is None
        assert await strategy.read_token(await strategy.write_token(user), manager) is not None
