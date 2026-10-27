from fastapi import APIRouter, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from fastapi_users import exceptions
from tracker.auth.backend import auth_backend
from tracker.auth.dependencies import (
    AuthManagerDep,
    CurrentUserToken,
    StrategyDep,
    fastapi_users,
)
from tracker.users.schema import LoginRequest, RegisterRequest, UserCreate, UserRead

router = APIRouter(prefix="/auth/api/v1", tags=["auth"], dependencies=[])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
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


@router.post("/login", status_code=status.HTTP_200_OK)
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


@router.get("/verify-email")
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
)
