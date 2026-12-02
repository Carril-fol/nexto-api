from typing import Annotated

from fastapi import APIRouter, Body, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from fastapi_users import exceptions
from pydantic import EmailStr
from tracker.auth.backend import auth_backend
from tracker.auth.dependencies import (
    AuthManagerDep,
    CurrentUserToken,
    StrategyDep,
    fastapi_users,
)
from tracker.shared.core.rate_limit import rate_limit
from tracker.users.schema import LoginRequest, RegisterRequest, UserCreate, UserRead

router = APIRouter(prefix="/auth/api/v1", tags=["auth"], dependencies=[])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[rate_limit(5, minutes=10)],
)
async def register(
    request: Request,
    data: RegisterRequest,
    auth_manager: AuthManagerDep,
):
    user_create = UserCreate(
        first_name=data.first_name,
        last_name=data.last_name,
        email=data.email,
        password=data.password,
    )

    try:
        user = await auth_manager.create(user_create, safe=True, request=request)
    except exceptions.UserAlreadyExists:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "REGISTER_USER_ALREADY_EXISTS") from None
    except exceptions.InvalidPasswordException as error:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail={"code": "REGISTER_INVALID_PASSWORD", "reason": error.reason},
        ) from error

    return user


@router.post("/login", status_code=status.HTTP_200_OK, dependencies=[rate_limit(5)])
async def login(
    request: Request,
    data: LoginRequest,
    auth_manager: AuthManagerDep,
    strategy: StrategyDep,
):
    credentials = OAuth2PasswordRequestForm(username=data.email, password=data.password)
    user = await auth_manager.authenticate(credentials)

    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "LOGIN_BAD_CREDENTIALS")
    if not user.is_verified:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "LOGIN_USER_NOT_VERIFIED")

    response = await auth_backend.login(strategy, user)
    await auth_manager.on_after_login(user, request, response)
    return response


@router.get("/verify-email", dependencies=[rate_limit(10)])
async def verify_email(
    token: str,
    auth_manager: AuthManagerDep,
):
    try:
        await auth_manager.verify(token)
    except exceptions.InvalidVerifyToken:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "VERIFY_USER_BAD_TOKEN") from None
    except exceptions.UserAlreadyVerified:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "VERIFY_USER_ALREADY_VERIFIED") from None

    return {"detail": "Successfully verified email"}


@router.post(
    "/request-verify-token",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[rate_limit(3, minutes=10)],
)
async def request_verify_token(
    request: Request,
    email: Annotated[EmailStr, Body(embed=True)],
    auth_manager: AuthManagerDep,
):
    # Same answer whatever happens, so the endpoint doesn't reveal which emails are registered
    try:
        user = await auth_manager.get_by_email(email)
        await auth_manager.request_verify(user, request)
    except (exceptions.UserNotExists, exceptions.UserInactive, exceptions.UserAlreadyVerified):
        pass
    return None


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    user_token: CurrentUserToken,
    strategy: StrategyDep,
):
    user, token = user_token
    return await auth_backend.logout(strategy, user, token)


router.include_router(
    fastapi_users.get_reset_password_router(),
    prefix="/reset-password",
    tags=["auth"],
    dependencies=[rate_limit(3, minutes=10)],
)
