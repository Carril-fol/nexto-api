from fastapi import APIRouter

from tracker.shared.core.config import settings

from tracker.auth.oauth.google import google_oauth_client
from tracker.auth.backend import auth_backend
from tracker.auth.dependencies import fastapi_users

router = APIRouter(
    prefix="/auth/google/api/v1",
    tags=["auth"],
    dependencies=[]
)

router.include_router(
    fastapi_users.get_oauth_router(
        google_oauth_client,
        auth_backend,
        settings.SECRET,
        associate_by_email=True,
        is_verified_by_default=True,
        redirect_url=settings.GOOGLE_REDIRECT_URL,
    ),
)