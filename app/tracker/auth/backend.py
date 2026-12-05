import hashlib
import hmac

from fastapi_users.authentication import AuthenticationBackend, CookieTransport, JWTStrategy
from fastapi_users.jwt import decode_jwt, generate_jwt
from tracker.shared.core.config import settings
from tracker.users.models import User

SESSION_SECONDS = 60 * 60 * 24 * 3


def password_fingerprint(user: User) -> str:
    """Changes whenever the password does, so tokens issued before stop working."""
    key = settings.JWT_SECRET.encode()
    return hmac.new(key, user.hashed_password.encode(), hashlib.sha256).hexdigest()[:32]


class SessionJWTStrategy(JWTStrategy):
    """JWT bound to the password: changing or resetting it closes every other session."""

    async def write_token(self, user: User) -> str:
        data = {"sub": str(user.id), "aud": self.token_audience, "pwd": password_fingerprint(user)}
        return generate_jwt(data, self.encode_key, self.lifetime_seconds, algorithm=self.algorithm)

    async def read_token(self, token, user_manager):
        user = await super().read_token(token, user_manager)  # checks signature and expiry
        if user is None:
            return None
        data = decode_jwt(token, self.decode_key, self.token_audience, algorithms=[self.algorithm])
        fingerprint = data.get("pwd")
        if not isinstance(fingerprint, str):  # token from before this check
            return None
        return user if hmac.compare_digest(fingerprint, password_fingerprint(user)) else None


def get_jwt_strategy() -> JWTStrategy:
    return SessionJWTStrategy(secret=settings.JWT_SECRET, lifetime_seconds=SESSION_SECONDS)


cookie_transport = CookieTransport(
    cookie_name="tracker_auth",
    cookie_max_age=SESSION_SECONDS,
    cookie_secure=settings.COOKIE_SECURE,
    cookie_httponly=True,
    cookie_samesite="lax",
)

auth_backend = AuthenticationBackend(
    name="cookie",
    transport=cookie_transport,
    get_strategy=get_jwt_strategy,
)
