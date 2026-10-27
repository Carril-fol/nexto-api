import uuid
from typing import Annotated

from fastapi import Depends
from fastapi_users import FastAPIUsers
from fastapi_users.authentication import Strategy
from tracker.auth.backend import auth_backend
from tracker.auth.manager import AuthManager, get_auth_manager
from tracker.users.models import User

fastapi_users = FastAPIUsers[User, uuid.UUID](get_auth_manager, [auth_backend])

current_verified_user = fastapi_users.current_user(active=True, verified=True)
get_current_user_token = fastapi_users.authenticator.current_user_token(active=True, verified=True)


CurrentUser = Annotated[User, Depends(current_verified_user)]
CurrentUserToken = Annotated[tuple[User, str], Depends(get_current_user_token)]
AuthManagerDep = Annotated[AuthManager, Depends(get_auth_manager)]
StrategyDep = Annotated[Strategy, Depends(auth_backend.get_strategy)]
