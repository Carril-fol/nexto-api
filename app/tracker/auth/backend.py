from fastapi_users.authentication import AuthenticationBackend, CookieTransport, JWTStrategy
from tracker.shared.core.config import settings

SESSION_SECONDS = 60 * 60 * 24 * 7


def get_jwt_strategy() -> JWTStrategy:
    return JWTStrategy(secret=settings.JWT_SECRET, lifetime_seconds=SESSION_SECONDS)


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
