"""Authentication endpoints: signup, login, logout, session check, optional Google OAuth."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.chaos.demo_service import ensure_demo_project_for_user
from backend.config import get_settings
from backend.db.models import User, UserSession
from backend.db.session import get_db
from backend.deps import (
    AuthContext,
    client_ip_from_request,
    get_optional_auth,
    is_cookie_secure,
    require_auth,
)
from backend.errors import AppError
from backend.rate_limit import login_rate_limiter
from backend.schemas.auth_projects import AuthResponse, LoginRequest, SignupRequest, UserOut
from backend.security import (
    constant_time_equals,
    generate_csrf_token,
    generate_session_token,
    hash_password,
    hash_session_token,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _set_auth_cookies(
    response: Response,
    request: Request,
    *,
    raw_session_token: str,
    csrf_token: str,
) -> None:
    settings = get_settings()
    secure = is_cookie_secure(request)
    max_age = settings.session_ttl_days * 86400
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_session_token,
        max_age=max_age,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        max_age=max_age,
        httponly=False,
        secure=secure,
        samesite="lax",
        path="/",
    )


def _clear_auth_cookies(response: Response, request: Request) -> None:
    settings = get_settings()
    secure = is_cookie_secure(request)
    response.delete_cookie(settings.session_cookie_name, path="/", secure=secure, samesite="lax")
    response.delete_cookie(settings.csrf_cookie_name, path="/", secure=secure, samesite="lax")


async def _create_session_for_user(
    db: AsyncSession,
    request: Request,
    user: User,
) -> tuple[str, str]:
    settings = get_settings()
    raw_token = generate_session_token()
    csrf_token = generate_csrf_token()
    now = datetime.now(UTC)
    session = UserSession(
        user_id=user.id,
        token_hash=hash_session_token(raw_token),
        csrf_token=csrf_token,
        expires_at=now + timedelta(days=settings.session_ttl_days),
        user_agent=request.headers.get("user-agent", "")[:300],
        ip_address=client_ip_from_request(request),
        last_seen_at=now,
    )
    db.add(session)
    await db.commit()
    return raw_token, csrf_token


@router.get("/providers")
async def auth_providers() -> dict[str, bool]:
    settings = get_settings()
    return {"google_auth_enabled": settings.google_auth_enabled}


@router.post("/signup", response_model=AuthResponse, status_code=201)
async def signup(
    payload: SignupRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    existing = await db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise AppError(
            code="email_exists",
            message="An account with this email already exists.",
            status_code=409,
        )

    user = User(
        email=payload.email,
        name=payload.name,
        password_hash=hash_password(payload.password),
        plan="free",
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    await ensure_demo_project_for_user(db, user.id)

    raw_token, csrf_token = await _create_session_for_user(db, request, user)
    _set_auth_cookies(response, request, raw_session_token=raw_token, csrf_token=csrf_token)

    return AuthResponse(
        user=UserOut.model_validate(user),
        csrf_token=csrf_token,
        google_auth_enabled=get_settings().google_auth_enabled,
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    settings = get_settings()
    ip = client_ip_from_request(request)
    ip_ok, ip_retry = await login_rate_limiter.check_and_record(
        f"login-ip:{ip}",
        limit=settings.login_rate_limit_ip_attempts,
        window_seconds=settings.login_rate_limit_window_seconds,
    )
    pair_ok, pair_retry = await login_rate_limiter.check_and_record(
        f"login:{ip}:{payload.email}",
        limit=settings.login_rate_limit_attempts,
        window_seconds=settings.login_rate_limit_window_seconds,
    )
    if not ip_ok or not pair_ok:
        retry_after = max(ip_retry, pair_retry)
        return JSONResponse(
            status_code=429,
            headers={"Retry-After": str(retry_after)},
            content={
                "error": {
                    "code": "rate_limited",
                    "message": (
                        f"Too many login attempts. Try again in {retry_after} seconds."
                    ),
                }
            },
        )  # type: ignore[return-value]

    user = await db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(user.password_hash, payload.password):
        raise AppError(
            code="invalid_credentials",
            message="Incorrect email or password.",
            status_code=401,
        )

    await login_rate_limiter.reset(f"login:{ip}:{payload.email}")
    raw_token, csrf_token = await _create_session_for_user(db, request, user)
    _set_auth_cookies(response, request, raw_session_token=raw_token, csrf_token=csrf_token)

    return AuthResponse(
        user=UserOut.model_validate(user),
        csrf_token=csrf_token,
        google_auth_enabled=settings.google_auth_enabled,
    )


@router.get("/me", response_model=AuthResponse)
async def get_me(
    request: Request,
    response: Response,
    auth: AuthContext | None = Depends(get_optional_auth),
) -> AuthResponse:
    if auth is None:
        raise AppError(code="unauthorized", message="Not signed in.", status_code=401)
    # Keep CSRF cookie synced on refresh so client always has it available.
    response.set_cookie(
        key=get_settings().csrf_cookie_name,
        value=auth.session.csrf_token,
        max_age=get_settings().session_ttl_days * 86400,
        httponly=False,
        secure=is_cookie_secure(request),
        samesite="lax",
        path="/",
    )
    return AuthResponse(
        user=UserOut.model_validate(auth.user),
        csrf_token=auth.session.csrf_token,
        google_auth_enabled=get_settings().google_auth_enabled,
    )


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, bool]:
    await db.delete(auth.session)
    await db.commit()
    _clear_auth_cookies(response, request)
    return {"ok": True}


def _google_redirect_uri(request: Request) -> str:
    settings = get_settings()
    if settings.google_redirect_uri:
        return settings.google_redirect_uri
    return str(request.url_for("google_callback"))


@router.get("/google/login")
async def google_login(request: Request) -> RedirectResponse:
    settings = get_settings()
    if not settings.google_auth_enabled:
        raise AppError(
            code="not_found", message="Google sign-in is not configured.", status_code=404
        )

    state = secrets.token_urlsafe(24)
    params = urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": _google_redirect_uri(request),
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        }
    )
    redirect = RedirectResponse(f"https://accounts.google.com/o/oauth2/v2/auth?{params}")
    redirect.set_cookie(
        "pp_oauth_state",
        state,
        max_age=600,
        httponly=True,
        secure=is_cookie_secure(request),
        samesite="lax",
        path="/api/auth/google",
    )
    return redirect


@router.get("/google/callback", name="google_callback")
async def google_callback(
    request: Request,
    code: str = "",
    state: str = "",
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    settings = get_settings()
    if not settings.google_auth_enabled:
        raise AppError(
            code="not_found", message="Google sign-in is not configured.", status_code=404
        )

    expected_state = request.cookies.get("pp_oauth_state")
    if not code or not constant_time_equals(state, expected_state):
        return RedirectResponse("/login?error=oauth_state_invalid")

    async with httpx.AsyncClient(timeout=10.0) as client:
        token_resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": _google_redirect_uri(request),
                "grant_type": "authorization_code",
            },
        )
        if token_resp.status_code != 200:
            return RedirectResponse("/login?error=oauth_exchange_failed")
        access_token = token_resp.json().get("access_token")
        info_resp = await client.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if info_resp.status_code != 200:
            return RedirectResponse("/login?error=oauth_userinfo_failed")
        info = info_resp.json()

    email = str(info.get("email") or "").strip().lower()
    sub = str(info.get("sub") or "").strip()
    name = str(info.get("name") or email.split("@")[0] or "User").strip()[:120]
    if not email or not sub:
        return RedirectResponse("/login?error=oauth_missing_email")

    user = await db.scalar(select(User).where((User.google_sub == sub) | (User.email == email)))
    if user is None:
        user = User(email=email, name=name, google_sub=sub, plan="free")
        db.add(user)
        await db.commit()
        await db.refresh(user)
        await ensure_demo_project_for_user(db, user.id)
    elif not user.google_sub:
        user.google_sub = sub
        await db.commit()

    raw_token, csrf_token = await _create_session_for_user(db, request, user)
    redirect = RedirectResponse("/app")
    redirect.delete_cookie("pp_oauth_state", path="/api/auth/google")
    _set_auth_cookies(redirect, request, raw_session_token=raw_token, csrf_token=csrf_token)
    return redirect
