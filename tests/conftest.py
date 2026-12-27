"""Pytest fixtures with isolated DATA_DIR, fresh database schema, and rate limit reset."""

from __future__ import annotations

from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from backend.config import get_settings
from backend.db import models as _models  # noqa: F401
from backend.db.base import Base
from backend.db.session import dispose_engine, get_engine, init_engine
from backend.main import create_app
from backend.rate_limit import login_rate_limiter
from backend.security import reset_encryption_cache


@pytest.fixture
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("SECRET_ENCRYPTION_KEY", "test-only-encryption-key-for-pytest-32bytes")
    monkeypatch.setenv("ALLOW_LOCAL_TARGETS", "false")
    monkeypatch.setenv("LOGIN_RATE_LIMIT_ATTEMPTS", "3")
    monkeypatch.setenv("LOGIN_RATE_LIMIT_IP_ATTEMPTS", "10")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_CLIENT_SECRET", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    get_settings.cache_clear()
    reset_encryption_cache()
    return data_dir


@pytest_asyncio.fixture
async def app_instance(isolated_env: Path):
    await login_rate_limiter.reset()
    settings = get_settings()
    init_engine(settings)
    async with get_engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    app = create_app()
    yield app
    await dispose_engine()
    get_settings.cache_clear()
    reset_encryption_cache()


@pytest_asyncio.fixture
async def client(app_instance):
    transport = ASGITransport(app=app_instance)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client
