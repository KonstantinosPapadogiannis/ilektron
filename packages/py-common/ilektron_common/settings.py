"""Service settings.

Values come from the process environment, then from the env file outside the repo
(default ``~/.config/ilektron/env``). Secrets are ``SecretStr`` so they never show up
in reprs, logs or error pages.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote_plus

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_ENV_FILE = Path.home() / ".config" / "ilektron" / "env"


def env_file_path() -> Path:
    return Path(os.environ.get("ILEKTRON_ENV_FILE") or DEFAULT_ENV_FILE)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ILEKTRON_",
        env_file=env_file_path(),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Literal["dev", "demo", "test"] = "dev"
    log_level: str = "INFO"

    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5442
    postgres_db: str = "ilektron"
    postgres_user: str = "ilektron"
    postgres_password: SecretStr = SecretStr("ilektron_dev")

    redis_url: str = "redis://127.0.0.1:6389/0"
    # HMAC key for the client ids in rate-limit keys (ADR 0015). Unset, each API process
    # draws its own at start; set it once several processes share one Redis.
    ratelimit_key: SecretStr | None = None

    # brands.yaml, exclusions.yaml, ...: the repo's config/ (mounted at /app/config in compose).
    config_dir: Path = Path("config")

    # OSRM's HTTP API, the roads of the ranking (ADR 0026): compose publishes it on this
    # port (profile routing); the api container reaches it as http://osrm:5000.
    osrm_url: str = "http://127.0.0.1:8714"

    # Inside containers the host is 0.0.0.0; compose publishes it on 127.0.0.1 only.
    worker_metrics_host: str = "127.0.0.1"
    worker_metrics_port: int = 8713

    anthropic_api_key: SecretStr | None = None
    elevenlabs_api_key: SecretStr | None = None
    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None

    @property
    def database_url(self) -> str:
        """Async SQLAlchemy URL. Contains the password: never log it."""
        return (
            f"postgresql+asyncpg://{self.postgres_user}:"
            f"{quote_plus(self.postgres_password.get_secret_value())}@"
            f"{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    def secret_values(self) -> list[str]:
        """Every configured secret, for the log redaction filter."""
        secrets = [
            self.postgres_password,
            self.anthropic_api_key,
            self.elevenlabs_api_key,
            self.google_client_secret,
            self.ratelimit_key,
        ]
        return [s.get_secret_value() for s in secrets if s and s.get_secret_value()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
