from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DISPATCH_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    database_url: str
    webhook_secret: SecretStr | None = None


@lru_cache
def get_settings() -> Settings:
    # pydantic-settings reads database_url from the environment, which mypy cannot see
    return Settings()  # type: ignore[call-arg]
