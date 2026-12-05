from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi_users import exceptions
from tracker.auth.backend import auth_backend
from tracker.auth.dependencies import AuthManagerDep, CurrentUser, CurrentUserToken, StrategyDep
from tracker.shared.core.rate_limit import rate_limit
from tracker.users.schema import PasswordChange, ProfileUpdate, UserRead, UserUpdate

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
