from fastapi import APIRouter, Request, status
from tracker.auth.backend import auth_backend
from tracker.auth.dependencies import AuthManagerDep, CurrentUser, CurrentUserToken, StrategyDep
from tracker.users.schema import ProfileUpdate, UserRead, UserUpdate

router = APIRouter(prefix="/users/api/v1", tags=["Users"])


@router.get("/me", response_model=UserRead)
async def get_me(user: CurrentUser):
    return user


@router.patch("/me", response_model=UserRead)
async def update_me(data: ProfileUpdate, user: CurrentUser, auth_manager: AuthManagerDep):
    """Update the profile. Only names: email and password changes need their own flows."""
    return await auth_manager.update(UserUpdate(**data.model_dump()), user, safe=True)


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
