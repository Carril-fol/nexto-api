import uuid
from typing import Annotated

from fastapi_users import schemas
from pydantic import BaseModel, EmailStr, StringConstraints, model_validator


class UserRead(schemas.BaseUser[uuid.UUID]):
    first_name: str | None = None
    last_name: str | None = None


class UserCreate(schemas.BaseUserCreate):
    first_name: str
    last_name: str


class UserUpdate(schemas.BaseUserUpdate):
    first_name: str | None = None
    last_name: str | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# Only names are stripped: stripping the password here would break login, which doesn't strip
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class EmailChangeRequest(BaseModel):
    new_email: EmailStr
    current_password: str


class EmailChangeConfirm(BaseModel):
    token: str


class ProfileUpdate(BaseModel):
    first_name: Name
    last_name: Name


class RegisterRequest(BaseModel):
    first_name: Name
    last_name: Name
    email: EmailStr
    password: str
    confirm_password: str

    @model_validator(mode="after")
    def passwords_match(self):
        if self.password != self.confirm_password:
            raise ValueError("Las contraseñas no coinciden")
        return self


class PasswordChange(BaseModel):
    current_password: str
    new_password: str
    confirm_password: str

    @model_validator(mode="after")
    def passwords_match(self):
        if self.new_password != self.confirm_password:
            raise ValueError("Las contraseñas no coinciden")
        return self
