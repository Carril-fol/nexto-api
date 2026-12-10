import html
import logging
import re
import uuid
from collections.abc import AsyncGenerator
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi_users import BaseUserManager, InvalidPasswordException, UUIDIDMixin, exceptions
from fastapi_users.db import SQLAlchemyUserDatabase
from fastapi_users.jwt import decode_jwt, generate_jwt
from sqlalchemy.ext.asyncio import AsyncSession
from tracker.auth.oauth.google import get_google_names
from tracker.auth.oauth.models import OAuthAccount
from tracker.shared.core.config import settings
from tracker.shared.core.database import get_async_db
from tracker.shared.infrastructure.mail import send_email
from tracker.shared.infrastructure.storage import delete_files_with_prefix
from tracker.users.models import User

logger = logging.getLogger(__name__)

CHANGE_EMAIL_AUDIENCE = "nexto:change-email"
CHANGE_EMAIL_SECONDS = 60 * 60
NAME_MAX_LENGTH = 100


class InvalidEmailChangeToken(Exception):
    pass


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

    # Emails are stored lowercase (lookups already ignore case): register, Google login and
    # email change are the only places one gets written.
    async def create(self, user_create, safe: bool = False, request: Request | None = None) -> User:
        user_create.email = user_create.email.lower()
        return await super().create(user_create, safe, request)

    async def oauth_callback(
        self,
        oauth_name: str,
        access_token: str,
        account_id: str,
        account_email: str,
        expires_at: int | None = None,
        refresh_token: str | None = None,
        request: Request | None = None,
        *,
        associate_by_email: bool = False,
        is_verified_by_default: bool = False,
    ) -> User:
        # Logins only need Google's account_id; its tokens would just be a liability if the DB
        # leaked. Calendar links don't use the API either.
        user = await super().oauth_callback(
            oauth_name,
            None,
            account_id,
            account_email.lower(),
            None,
            None,
            request,
            associate_by_email=associate_by_email,
            is_verified_by_default=is_verified_by_default,
        )
        if not user.first_name or not user.last_name:
            await self._fill_name_from_google(user, access_token)
        return user

    async def _fill_name_from_google(self, user: User, access_token: str) -> None:
        """Only empty fields: a name the user typed in Configuración always wins. Best effort: if
        Google fails, the login goes on without a name."""
        try:
            first, last = await get_google_names(access_token)
        except Exception:
            logger.warning("Could not read the Google name of user %s", user.id)
            return
        changes = {
            field: value.strip()[:NAME_MAX_LENGTH]
            for field, value in (("first_name", first), ("last_name", last))
            if value and value.strip() and not getattr(user, field)
        }
        if changes:
            await self.user_db.update(user, changes)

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

    async def request_email_change(self, user: User, new_email: str) -> None:
        """Mail a confirmation link to the new address and a heads-up to the current one."""
        new_email = new_email.lower()
        if new_email == user.email.lower():
            raise exceptions.UserAlreadyExists()  # nothing to change
        if await self.user_db.get_by_email(new_email):
            raise exceptions.UserAlreadyExists()
        # The current email in the token makes it single-use: once changed, it no longer matches
        token = generate_jwt(
            {
                "sub": str(user.id),
                "old": user.email,
                "new": new_email,
                "aud": CHANGE_EMAIL_AUDIENCE,
            },
            settings.VERIFY_SECRET,
            CHANGE_EMAIL_SECONDS,
        )
        link = f"{settings.FRONTEND_URL}/confirm-email?token={token}"
        await send_email(
            subject="Confirmá tu nuevo email",
            recipients=[new_email],
            body=(
                f"<p>Hacé click <a href='{link}'>acá</a> para usar este email en tu cuenta de "
                "Nexto. El link vence en 1 hora.</p>"
            ),
        )
        await send_email(
            subject="Pidieron cambiar el email de tu cuenta",
            recipients=[user.email],
            body=(
                f"<p>Se pidió cambiar el email de tu cuenta de Nexto a {html.escape(new_email)}. "
                "Si no fuiste vos, cambiá tu contraseña.</p>"
            ),
        )

    async def confirm_email_change(self, token: str) -> User:
        try:
            data = decode_jwt(token, settings.VERIFY_SECRET, [CHANGE_EMAIL_AUDIENCE])
            user = await self.get(self.parse_id(data["sub"]))
        except (jwt.PyJWTError, KeyError, exceptions.UserNotExists, exceptions.InvalidID):
            raise InvalidEmailChangeToken() from None
        if user.email != data["old"]:  # already used, or the email changed since
            raise InvalidEmailChangeToken()
        if await self.user_db.get_by_email(data["new"]):
            raise exceptions.UserAlreadyExists()
        # Through user_db: the manager's update would mark the account unverified.
        # The Google link stays: logins find it by Google account id first, so the same Google
        # account keeps opening this account with the new email.
        return await self.user_db.update(user, {"email": data["new"]})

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
