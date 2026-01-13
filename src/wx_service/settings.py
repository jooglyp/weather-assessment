from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="WX_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    db_url: str = Field(
        default="postgresql+psycopg://wx:wx@localhost:5432/wx",
        description="SQLAlchemy database URL",
    )
    log_level: str = Field(default="INFO")

    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)

    api_limit_default: int = Field(default=100)
    api_limit_max: int = Field(default=1000)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
