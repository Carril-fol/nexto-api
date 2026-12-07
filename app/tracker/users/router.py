from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi_users import exceptions
from tracker.auth.backend import auth_backend
from tracker.auth.dependencies import AuthManagerDep, CurrentUser, CurrentUserToken, StrategyDep
from tracker.auth.manager import InvalidEmailChangeToken
from tracker.shared.core.rate_limit import rate_limit
from tracker.users.schema import (
    EmailChangeConfirm,
    EmailChangeRequest,
    PasswordChange,
    ProfileUpdate,
    UserRead,
    UserUpdate,
)

router = APIRouter(prefix="/users/api/v1", tags=["Users"])


@router.get("/me", response_model=UserRead)
async def get_me(user: CurrentUser):
    return user


@router.patch("/me", response_model=UserRead)
async def update_me(data: ProfileUpdate, user: CurrentUser, auth_manager: AuthManagerDep):
    """Update the profile. Only names: email and password changes need their own flows."""
    return await auth_manager.update(UserUpdate(**data.model_dump()), user, safe=True)


@router.post("/me/password", dependencies=[rate_limit(5)])
async def change_password(
    data: PasswordChange, user: CurrentUser, auth_manager: AuthManagerDep, strategy: StrategyDep
):
    """Change the password, asking for the current one: a stolen session can't take the account."""
    verified, _ = auth_manager.password_helper.verify_and_update(
        data.current_password, user.hashed_password
    )
    if not verified:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "CHANGE_PASSWORD_BAD_CURRENT")
    try:
        user = await auth_manager.update(UserUpdate(password=data.new_password), user, safe=True)
    except exceptions.InvalidPasswordException as error:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail={"code": "CHANGE_PASSWORD_INVALID_PASSWORD", "reason": error.reason},
        ) from error
    # The new password invalidates every session token, this one included: issue a fresh cookie
    login = await auth_backend.login(strategy, user)
    response = JSONResponse({"msg": "Password updated"})
    response.headers.append("set-cookie", login.headers["set-cookie"])
    return response


@router.post("/me/email", dependencies=[rate_limit(5)])
async def request_email_change(
    data: EmailChangeRequest, user: CurrentUser, auth_manager: AuthManagerDep
):
    """Mail a confirmation link to the new email. The email only changes once it's confirmed."""
    verified, _ = auth_manager.password_helper.verify_and_update(
        data.current_password, user.hashed_password
    )
    if not verified:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "CHANGE_EMAIL_BAD_PASSWORD")
    try:
        await auth_manager.request_email_change(user, data.new_email)
    except exceptions.UserAlreadyExists:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "CHANGE_EMAIL_ALREADY_EXISTS") from None
    return {"msg": "Confirmation email sent"}


# No session needed: the link may be opened in another browser, and the token proves the request
@router.post("/me/email/confirm", dependencies=[rate_limit(10)])
async def confirm_email_change(data: EmailChangeConfirm, auth_manager: AuthManagerDep):
    try:
        await auth_manager.confirm_email_change(data.token)
    except InvalidEmailChangeToken:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "CHANGE_EMAIL_BAD_TOKEN") from None
    except exceptions.UserAlreadyExists:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "CHANGE_EMAIL_ALREADY_EXISTS") from None
    return {"msg": "Email updated"}


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_me(
    request: Request,
    user_token: CurrentUserToken,
    auth_manager: AuthManagerDep,
    strategy: StrategyDep,
):
    """Delete the account with its applications, curriculums and stored PDFs."""
    user, token = user_token
    await auth_manager.delete(user, request)
    # Clears the session cookie
    return await auth_backend.logout(strategy, user, token)
