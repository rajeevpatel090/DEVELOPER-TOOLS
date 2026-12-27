"""Async SQLAlchemy 2 engine and session helpers."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from backend.config import Settings, get_settings

logger = logging.getLogger(__name__)

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None
_backend_name: str = "unknown"


def _build_engine(settings: Settings) -> tuple[AsyncEngine, str]:
    db_url, connect_args, backend = settings.resolved_database_url
    kwargs: dict[str, Any] = {
        "echo": False,
        "pool_pre_ping": True,
        "connect_args": connect_args,
    }
    if backend == "postgresql":
        # Stay within Embarko's 3-connection Postgres cap.
        pool_size = min(settings.db_pool_size, 2)
        max_overflow = min(settings.db_max_overflow, max(0, 3 - pool_size))
        kwargs.update(
            {
                "pool_size": pool_size,
                "max_overflow": max_overflow,
                "pool_recycle": 300,
                "pool_timeout": 15,
            }
        )

    engine = create_async_engine(db_url, **kwargs)
    if backend == "sqlite":
        @event.listens_for(engine.sync_engine, "connect")
        def _set_sqlite_pragmas(dbapi_conn: Any, _record: Any) -> None:
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=10000")
            cursor.close()

    return engine, backend


def init_engine(settings: Settings | None = None) -> AsyncEngine:
    global _engine, _session_factory, _backend_name
    cfg = settings or get_settings()
    _engine, _backend_name = _build_engine(cfg)
    _session_factory = async_sessionmaker(
        bind=_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    return _engine


def get_engine() -> AsyncEngine:
    if _engine is None:
        return init_engine()
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    if _session_factory is None:
        init_engine()
    assert _session_factory is not None
    return _session_factory


def get_backend_name() -> str:
    if _engine is None:
        init_engine()
    return _backend_name


async def get_db() -> AsyncIterator[AsyncSession]:
    factory = get_session_factory()
    async with factory() as session:
        yield session


async def wait_for_database(max_attempts: int = 10, base_delay: float = 0.5) -> None:
    """Retry connecting on startup (managed Postgres may briefly refuse on wake)."""
    engine = get_engine()
    last_error: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            logger.info("Database connection ready (%s).", _backend_name)
            return
        except Exception as exc:  # pragma: no cover - transient startup retry
            last_error = exc
            if attempt == max_attempts:
                break
            delay = min(base_delay * attempt, 3.0)
            logger.warning(
                "Database unavailable (attempt %d/%d), retrying in %.1fs: %s",
                attempt,
                max_attempts,
                delay,
                type(exc).__name__,
            )
            await asyncio.sleep(delay)
    assert last_error is not None
    raise last_error


async def dispose_engine() -> None:
    global _engine, _session_factory, _backend_name
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _session_factory = None
    _backend_name = "unknown"
