"""Tests for env settings, DATABASE_URL normalization, and structured secret-safe logs."""

from __future__ import annotations

import json
import logging
import ssl

import pytest

from backend.config import normalize_database_url
from backend.logging_config import JsonLogFormatter, redact_secrets


def test_normalize_postgres_url_require_ssl() -> None:
    url, args, backend = normalize_database_url(
        "postgres://user:pass@db.embarko.internal:5432/app?sslmode=require&channel_binding=require"
    )
    assert backend == "postgresql"
    assert url == "postgresql+asyncpg://user:pass@db.embarko.internal:5432/app"
    assert args["ssl"] == "require"


def test_normalize_postgresql_verify_full_ssl() -> None:
    url, args, backend = normalize_database_url(
        "postgresql://user:pass@host:5432/db?sslmode=verify-full&application_name=payparakh"
    )
    assert backend == "postgresql"
    assert url == "postgresql+asyncpg://user:pass@host:5432/db?application_name=payparakh"
    assert isinstance(args["ssl"], ssl.SSLContext)
    assert args["ssl"].check_hostname is True


def test_normalize_sync_postgres_driver_to_asyncpg() -> None:
    url, args, backend = normalize_database_url(
        "postgresql+psycopg2://u:p@localhost:5432/db?sslmode=disable"
    )
    assert backend == "postgresql"
    assert url == "postgresql+asyncpg://u:p@localhost:5432/db"
    assert args["ssl"] is False


def test_normalize_sqlite_url() -> None:
    url, args, backend = normalize_database_url("sqlite:///./local.db")
    assert backend == "sqlite"
    assert url == "sqlite+aiosqlite:///./local.db"
    assert "timeout" in args


def test_normalize_rejects_unsupported_scheme() -> None:
    with pytest.raises(ValueError, match="Unsupported database URL scheme"):
        normalize_database_url("mysql://root:pass@localhost/db")


def test_json_log_formatter_redacts_secrets() -> None:
    formatter = JsonLogFormatter()
    msg_live = "sk_" + "live_abc123"
    record = logging.LogRecord(
        name="backend.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=f"Secrets whsec_secret123 {msg_live} postgres://admin:pw@host/db",
        args=(),
        exc_info=None,
    )
    rendered = json.loads(formatter.format(record))
    flt_msg = rendered["message"]
    assert "whsec_secret123" not in flt_msg
    assert msg_live not in flt_msg
    assert ":pw@" not in flt_msg
    assert "[REDACTED]" in flt_msg
    assert "ts" in rendered
    assert "request_id" in rendered


def test_redact_secrets_masks_bearer_and_rk_live() -> None:
    raw = "Authorization: Bearer tok_12345 rk_live_xyz987"
    out = redact_secrets(raw)
    assert "tok_12345" not in out
    assert "rk_live_xyz987" not in out
