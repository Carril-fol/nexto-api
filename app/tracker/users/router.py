from fastapi import APIRouter, Request, status
from tracker.auth.backend import auth_backend
from tracker.auth.dependencies import AuthManagerDep, CurrentUserToken, StrategyDep

router = APIRouter(prefix="/users/api/v1", tags=["Users"])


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
