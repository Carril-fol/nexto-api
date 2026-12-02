import html
import logging
import re
import uuid
from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, Request
from fastapi_users import BaseUserManager, InvalidPasswordException, UUIDIDMixin
from fastapi_users.db import SQLAlchemyUserDatabase
from sqlalchemy.ext.asyncio import AsyncSession
from tracker.auth.oauth.models import OAuthAccount
from tracker.shared.core.config import settings
from tracker.shared.core.database import get_async_db
from tracker.shared.infrastructure.mail import send_email
from tracker.shared.infrastructure.storage import delete_files_with_prefix
from tracker.users.models import User

logger = logging.getLogger(__name__)

PASSWORD_REGEX = re.compile(
    r"^(?=.*\d)"
    r"(?=.*[a-z])"
    r"(?=.*[A-Z])"
    r"(?=.*[^A-Za-z0-9\s])"
    r"\S{8,128}$"
)


class AuthManager(UUIDIDMixin, BaseUserManager[User, uuid.UUID]):
    reset_password_token_secret = settings.RESET_PASSWORD_SECRET
    verification_token_secret = settings.VERIFY_SECRET

    async def on_after_forgot_password(
        self, user: User, token: str, request: Request | None = None
    ):
        link = f"{settings.FRONTEND_URL}/reset-password?token={token}"
        await send_email(
            subject="Recuperá tu contraseña",
            recipients=[user.email],
            body=f"<p>Hacé click <a href='{link}'>acá</a> para cambiar tu contraseña.</p>",
        )

    async def on_after_register(self, user: User, request: Request | None = None):
        if not user.is_verified:
            # The user is already committed here; a mail failure must not turn the
            # registration into a 500. They can ask again via /request-verify-token.
            try:
                await self.request_verify(user, request)
            except Exception:
                logger.exception("Could not send verification email to user %s", user.id)

    async def on_after_request_verify(self, user: User, token: str, request: Request | None = None):
        link = f"{settings.FRONTEND_URL}/verify-email?token={token}"
        await send_email(
            subject="Verificá tu email",
            recipients=[user.email],
            body=(
                f"<p>Hola {html.escape(user.first_name or '')}, hacé click "
                f"<a href='{link}'>acá</a> para verificar tu cuenta.</p>"
            ),
        )

    async def on_after_delete(self, user: User, request: Request | None = None):
        # After the DB delete is committed, not before: if it failed we'd have rows pointing to
        # deleted files. If this fails instead, the curriculums cleanup job removes the leftovers.
        try:
            await delete_files_with_prefix(f"{user.id}/")
        except Exception:
            logger.exception("Could not delete bucket files of deleted user %s", user.id)

    async def validate_password(self, password: str, user: User) -> None:
        """
        Validate password using regex.

        The function receives the password and the user instance, and uses the regex
        to check that the password meets the requirements.
        """
        if not PASSWORD_REGEX.match(password):
            raise InvalidPasswordException(
                reason=(
                    "The password must be between 8 and 128 characters, with no spaces, "
                    "and include a number, a lowercase letter, a capital letter "
                    "and a special character"
                )
            )
        if user.email in password:
            raise InvalidPasswordException(reason="The password can't contain the email")


async def get_user_db(
    session: Annotated[AsyncSession, Depends(get_async_db)],
) -> AsyncGenerator[SQLAlchemyUserDatabase]:
    yield SQLAlchemyUserDatabase(session, User, OAuthAccount)


async def get_auth_manager(
    user_db: Annotated[SQLAlchemyUserDatabase, Depends(get_user_db)],
) -> AsyncGenerator[AuthManager]:
    yield AuthManager(user_db)
