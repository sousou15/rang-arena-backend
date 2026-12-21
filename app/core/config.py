from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

DEV_PASSWORD = "rang_local_password"
DEV_SERVER_KEY = "rang-local-result-key-not-for-production-2026"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    environment: Literal["development", "test", "production"] = "development"
    postgres_user: str = "rang"
    postgres_password: SecretStr = SecretStr(DEV_PASSWORD)
    postgres_db: str = "rang_arena"
    postgres_host: str = "db"
    postgres_port: int = 5432
    database_url: SecretStr | None = None

    public_base_url: str = "http://localhost:8000"
    smtp_host: str = "mailpit"
    smtp_port: int = 1025
    smtp_mode: Literal["plain", "starttls", "ssl"] = "plain"
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")
    mail_from: str = "Rang Arena <noreply@rang.test>"
    server_api_key: SecretStr = SecretStr(DEV_SERVER_KEY)

    access_minutes: int = Field(default=30, ge=1, le=1440)
    refresh_days: int = Field(default=30, ge=1, le=90)
    short_session_hours: int = Field(default=12, ge=1, le=168)
    activation_hours: int = Field(default=24, ge=1, le=168)
    reset_minutes: int = Field(default=30, ge=1, le=1440)
    max_characters: int = Field(default=10, ge=1, le=100)
    game_ticket_seconds: int = Field(default=60, ge=10, le=600)
    # Address returned with each ticket: where the client should open ENet.
    game_server_host: str = "127.0.0.1"
    game_server_port: int = Field(default=7777, ge=1, le=65535)
    enable_docs: bool = True

    @model_validator(mode="after")
    def validate_settings(self):
        if not self.public_base_url.startswith(("http://", "https://")):
            raise ValueError("PUBLIC_BASE_URL must be an HTTP(S) URL")
        if len(self.server_api_key.get_secret_value()) < 32:
            raise ValueError("SERVER_API_KEY must contain at least 32 characters")
        if self.environment == "production":
            if self.server_api_key.get_secret_value() == DEV_SERVER_KEY:
                raise ValueError("Set a unique SERVER_API_KEY in production")
            if self.postgres_password.get_secret_value() == DEV_PASSWORD:
                raise ValueError("Set a unique POSTGRES_PASSWORD in production")
            if not self.public_base_url.startswith("https://"):
                raise ValueError("PUBLIC_BASE_URL must use HTTPS in production")
            if self.smtp_mode == "plain":
                raise ValueError("Use STARTTLS or SSL for production SMTP")
            if self.database_url is not None:
                raise ValueError("Use POSTGRES_* credentials in production")
        return self

    @property
    def sqlalchemy_url(self) -> str | URL:
        if self.database_url:
            return self.database_url.get_secret_value()
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
