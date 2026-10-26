import uuid

from fastapi_users import FastAPIUsers

from tracker.auth.manager import get_auth_manager
from tracker.auth.backend import auth_backend

from tracker.users.models import User

fastapi_users = FastAPIUsers[User, uuid.UUID](get_auth_manager, [auth_backend])

current_active_user = fastapi_users.current_user(active=True)
current_verified_user = fastapi_users.current_user(active=True, verified=True)
get_current_user_token = fastapi_users.authenticator.current_user_token(active=True, verified=True)
