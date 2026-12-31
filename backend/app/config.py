"""Settings read from environment variables. Nothing secret has a default value."""

from functools import lru_cache
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

from pydantic import SecretStr, computed_field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# libpq options that providers such as Neon add to the URL. asyncpg does not accept them.
LIBPQ_ONLY_OPTIONS = {"sslmode", "channel_binding"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    environment: Literal["local", "test", "production"] = "local"
    log_level: str = "INFO"
    app_timezone: str = "Asia/Kolkata"

    database_url: SecretStr
    mongo_url: SecretStr
    mongo_database: str = "theekho"
    redis_url: SecretStr

    jwt_secret: SecretStr
    access_token_minutes: int = 15
    refresh_token_days: int = 14

    cors_origins: str = "http://localhost:3000"
    cron_secret: SecretStr
    run_worker_in_api: bool = True

    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.8-flash"
    gemini_timeout_seconds: int = 40
    gemini_calls_per_day: int = 200

    storage_bucket: str | None = None
    storage_endpoint_url: str | None = None
    storage_access_key_id: SecretStr | None = None
    storage_secret_access_key: SecretStr | None = None
    local_storage_dir: str = "./uploads"
    max_upload_mb: int = 4

    vapid_public_key: str | None = None
    vapid_private_key: SecretStr | None = None
    vapid_contact: str = "mailto:team@example.com"

    @field_validator("jwt_secret", "cron_secret")
    @classmethod
    def secret_is_long_enough(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("must be at least 32 characters; see .env.example")
        return value

    @computed_field
    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def timezone(self) -> ZoneInfo:
        return ZoneInfo(self.app_timezone)

    @property
    def async_database_url(self) -> str:
        """Turn a provider URL (postgres://...?sslmode=require) into one asyncpg accepts."""
        parts = urlsplit(self.database_url.get_secret_value())
        options = [(k, v) for k, v in parse_qsl(parts.query) if k not in LIBPQ_ONLY_OPTIONS]
        return urlunsplit(("postgresql+asyncpg", parts.netloc, parts.path, urlencode(options), ""))

    @property
    def database_needs_tls(self) -> bool:
        query = dict(parse_qsl(urlsplit(self.database_url.get_secret_value()).query))
        return query.get("sslmode") in {"require", "verify-ca", "verify-full"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
