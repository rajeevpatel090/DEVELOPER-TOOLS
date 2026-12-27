"""Environment-driven settings and DATABASE_URL asyncpg normalization."""

from __future__ import annotations

import ssl
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_SSL_REQUIRE_MODES = {"require", "prefer", "allow"}
_SSL_VERIFY_MODES = {"verify-ca", "verify-full"}
_STRIPPED_ASYNCPG_PARAMS = {"sslmode", "channel_binding", "sslnegotiation"}


def normalize_database_url(raw_url: str) -> tuple[str, dict[str, Any], str]:
    """Normalize a database URL for SQLAlchemy async engines.

    Returns ``(sqlalchemy_url, connect_args, backend_name)``.
    Preserves SSL behavior for ``asyncpg`` because asyncpg rejects ``sslmode``
    as a raw query parameter.
    """
    url = raw_url.strip()
    if not url:
        raise ValueError("DATABASE_URL must not be empty.")

    if url.startswith("sqlite"):
        if url.startswith("sqlite://") and not url.startswith("sqlite+aiosqlite://"):
            url = url.replace("sqlite://", "sqlite+aiosqlite://", 1)
        return url, {"timeout": 15}, "sqlite"

    parsed = urlsplit(url)
    scheme = parsed.scheme.lower()
    if scheme == "postgres" or scheme == "postgresql" or scheme.startswith("postgresql+"):
        async_scheme = "postgresql+asyncpg"
    else:
        raise ValueError(f"Unsupported database URL scheme: {parsed.scheme!r}")

    sslmode: str | None = None
    filtered_params: list[tuple[str, str]] = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        lower_key = key.lower()
        if lower_key == "sslmode":
            sslmode = value.lower()
        if lower_key in _STRIPPED_ASYNCPG_PARAMS:
            continue
        filtered_params.append((key, value))

    connect_args: dict[str, Any] = {}
    if sslmode in _SSL_REQUIRE_MODES:
        connect_args["ssl"] = "require"
    elif sslmode in _SSL_VERIFY_MODES:
        ctx = ssl.create_default_context()
        ctx.check_hostname = sslmode == "verify-full"
        connect_args["ssl"] = ctx
    elif sslmode == "disable":
        connect_args["ssl"] = False

    rebuilt = urlunsplit(
        (async_scheme, parsed.netloc, parsed.path, urlencode(filtered_params), parsed.fragment)
    )
    return rebuilt, connect_args, "postgresql"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "PayParakh"
    app_env: str = Field(default="development")
    version: str = "0.1.0"
    port: int = Field(default=8000, ge=1, le=65535)
    data_dir: Path = Field(default=Path("./data"))
    log_level: str = Field(default="INFO")
    log_format: str = Field(default="json")

    database_url: str | None = Field(default=None)
    # Embarko allows up to 3 concurrent Postgres connections.
    db_pool_size: int = Field(default=2, ge=1, le=3)
    db_max_overflow: int = Field(default=1, ge=0, le=2)

    allow_local_targets: bool = Field(default=False)
    outbound_timeout_seconds: float = Field(default=10.0, ge=1.0, le=30.0)
    max_response_bytes: int = Field(default=65_536, ge=1024, le=1_048_576)

    # Auth, sessions & encryption at rest (M2)
    secret_encryption_key: str | None = Field(default=None)
    cookie_secure: bool | None = Field(default=None)
    session_ttl_days: int = Field(default=14, ge=1, le=90)
    session_cookie_name: str = Field(default="pp_session")
    csrf_cookie_name: str = Field(default="pp_csrf")
    login_rate_limit_attempts: int = Field(default=10, ge=1, le=100)
    login_rate_limit_ip_attempts: int = Field(default=30, ge=1, le=500)
    login_rate_limit_window_seconds: int = Field(default=900, ge=10, le=3600)

    google_client_id: str | None = Field(default=None)
    google_client_secret: str | None = Field(default=None)
    google_redirect_uri: str | None = Field(default=None)

    # Billing (Stripe test mode only) — M5
    stripe_secret_key: str | None = Field(default=None)
    stripe_webhook_secret: str | None = Field(default=None)
    stripe_pro_price_id: str | None = Field(default=None)
    app_base_url: str = Field(default="http://localhost:8000")

    # AI chat assistant — M5
    llm_provider: str | None = Field(default=None)
    llm_api_key: str | None = Field(default=None)
    llm_model: str | None = Field(default=None)
    llm_base_url: str = Field(default="https://api.openai.com/v1")
    llm_timeout_seconds: float = Field(default=25.0, ge=3.0, le=60.0)
    chat_max_message_chars: int = Field(default=1200, ge=100, le=4000)
    chat_max_history_messages: int = Field(default=12, ge=2, le=40)
    chat_rate_limit_user_per_hour: int = Field(default=30, ge=1, le=200)
    chat_rate_limit_anon_per_hour: int = Field(default=8, ge=1, le=100)

    @property
    def resolved_data_dir(self) -> Path:
        return self.data_dir.expanduser().resolve()

    @property
    def resolved_database_url(self) -> tuple[str, dict[str, Any], str]:
        if self.database_url and self.database_url.strip():
            return normalize_database_url(self.database_url)
        self.resolved_data_dir.mkdir(parents=True, exist_ok=True)
        sqlite_path = self.resolved_data_dir / "payparakh.db"
        return f"sqlite+aiosqlite:///{sqlite_path.as_posix()}", {"timeout": 15}, "sqlite"

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def google_auth_enabled(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def ai_enabled(self) -> bool:
        return bool(self.llm_api_key and self.llm_model)

    def ensure_dirs(self) -> None:
        self.resolved_data_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings
