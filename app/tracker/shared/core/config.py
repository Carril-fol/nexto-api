from typing import Literal

from pydantic import EmailStr, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    ENV: Literal["development", "production"] = "production"

    JWT_SECRET: str
    RESET_PASSWORD_SECRET: str
    VERIFY_SECRET: str
    OAUTH_STATE_SECRET: str

    DATABASE_URL: str
    FRONTEND_URL: str

    MAIL_USERNAME: str
    MAIL_PASSWORD: SecretStr
    MAIL_FROM: EmailStr
    MAIL_SERVER: str
    MAIL_PORT: int = 587
    MAIL_STARTTLS: bool
    MAIL_SSL_TLS: bool

    COOKIE_SECURE: bool = True

    GOOGLE_CLIENT_ID: str
    GOOGLE_CLIENT_SECRET: str
    GOOGLE_REDIRECT_URL: str

    AWS_ENDPOINT_URL_S3: str
    AWS_ACCESS_KEY_ID: str
    AWS_SECRET_ACCESS_KEY: str
    AWS_REGION: str
    S3_BUCKET: str = "curriculums"


settings = Settings()
