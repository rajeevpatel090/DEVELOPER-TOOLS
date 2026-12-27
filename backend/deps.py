"""FastAPI dependencies for DB-backed sessions, auth guards, and CSRF protection."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlsplit

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.config import get_settings
from backend.db.models import User, UserSession
from backend.db.session import get_db
from backend.errors import AppError
from backend.security import constant_time_equals, hash_session_token

_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: UserSession


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def client_ip_from_request(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    if request.client and request.client.host:
        return request.client.host[:64]
    return "unknown"


def is_cookie_secure(request: Request) -> bool:
    settings = get_settings()
    if settings.cookie_secure is not None:
        return settings.cookie_secure
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme).lower()
    return proto == "https" or settings.is_production


def _check_origin_if_present(request: Request) -> None:
    origin = request.headers.get("origin")
    if not origin:
        return
    origin_host = (urlsplit(origin).hostname or "").lower()
    request_host = (request.headers.get("host") or request.url.hostname or "").split(":")[0].lower()
    if origin_host and request_host and origin_host != request_host:
        raise AppError(
            code="csrf_origin_mismatch",
            message="Cross-origin request rejected.",
            status_code=403,
        )


async def get_optional_auth(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AuthContext | None:
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        return None

    token_hash = hash_session_token(raw_token)
    session = await db.scalar(
        select(UserSession)
        .options(selectinload(UserSession.user))
        .where(UserSession.token_hash == token_hash)
    )
    if session is None:
        return None

    now = datetime.now(UTC)
    if _ensure_utc(session.expires_at) <= now:
        await db.delete(session)
        await db.commit()
        return None

    return AuthContext(user=session.user, session=session)


async def require_auth(
    request: Request,
    auth: AuthContext | None = Depends(get_optional_auth),
) -> AuthContext:
    if auth is None:
        raise AppError(
            code="unauthorized",
            message="Sign in required.",
            status_code=401,
        )
    if request.method.upper() in _UNSAFE_METHODS:
        _check_origin_if_present(request)
        header_token = request.headers.get("x-csrf-token")
        if not constant_time_equals(header_token, auth.session.csrf_token):
            raise AppError(
                code="csrf_invalid",
                message="Missing or invalid CSRF token.",
                status_code=403,
            )
    return auth
