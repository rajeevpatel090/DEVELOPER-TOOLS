"""Projects CRUD, encrypted secret storage, domain verification, and check URL test."""

from __future__ import annotations

import json
import math
import time
from datetime import UTC, datetime
from urllib.parse import urlencode, urlsplit, urlunsplit

import httpx
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.billing_limits import enforce_project_quota
from backend.config import get_settings
from backend.db.models import Project
from backend.db.session import get_db
from backend.deps import AuthContext, require_auth
from backend.errors import AppError
from backend.schemas.auth_projects import (
    ConnectionTestResult,
    DomainVerifyResult,
    PaginatedProjects,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
    TestConnectionPreviewRequest,
)
from backend.security import (
    decrypt_secret,
    encrypt_secret,
    generate_verification_token,
    mask_secret,
    reject_live_stripe_key,
)
from backend.security_ssrf import extract_domain, safe_request, validate_url_syntax

router = APIRouter(prefix="/api/projects", tags=["projects"])

VERIFY_PATH = "/.well-known/paychaos-verify.txt"
ALLOWED_ORDER_STATUSES = {"paid", "refunded", "none"}


def _to_project_out(project: Project) -> ProjectOut:
    return ProjectOut(
        id=project.id,
        name=project.name,
        webhook_url=project.webhook_url,
        check_url=project.check_url,
        check_token_preview=project.check_token_preview,
        webhook_secret_preview=project.webhook_secret_preview,
        domain=project.domain,
        verification_token=project.verification_token,
        verification_path=VERIFY_PATH,
        is_domain_verified=project.is_domain_verified,
        verified_at=project.verified_at,
        is_demo=project.is_demo,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


async def _get_owned_project(db: AsyncSession, user_id: str, project_id: str) -> Project:
    project = await db.scalar(
        select(Project).where(Project.id == project_id, Project.user_id == user_id)
    )
    if project is None:
        raise AppError(code="not_found", message="Project not found.", status_code=404)
    return project


def _build_check_probe_url(check_url: str, payment_intent_id: str) -> str:
    parsed = urlsplit(check_url.strip())
    query = parsed.query
    added = urlencode({"payment_intent": payment_intent_id})
    next_query = f"{query}&{added}" if query else added
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", next_query, ""))


async def _probe_check_url(check_url: str, check_token: str) -> ConnectionTestResult:
    settings = get_settings()
    probe_url = _build_check_probe_url(check_url, "pi_payparakh_conn_test")
    started = time.perf_counter()
    try:
        resp = await safe_request(
            "GET",
            probe_url,
            headers={"X-PayChaos-Token": check_token, "Accept": "application/json"},
            allow_local=settings.allow_local_targets,
            timeout_seconds=settings.outbound_timeout_seconds,
            max_response_bytes=settings.max_response_bytes,
        )
    except AppError as exc:
        latency_ms = int((time.perf_counter() - started) * 1000)
        return ConnectionTestResult(
            reachable=False,
            contract_valid=False,
            status_code=None,
            latency_ms=latency_ms,
            message=exc.message,
        )
    except httpx.TimeoutException:
        latency_ms = int((time.perf_counter() - started) * 1000)
        return ConnectionTestResult(
            reachable=False,
            contract_valid=False,
            status_code=None,
            latency_ms=latency_ms,
            message=f"Timed out after {settings.outbound_timeout_seconds:.0f}s.",
        )
    except Exception as exc:
        latency_ms = int((time.perf_counter() - started) * 1000)
        return ConnectionTestResult(
            reachable=False,
            contract_valid=False,
            status_code=None,
            latency_ms=latency_ms,
            message=f"Connection failed ({type(exc).__name__}).",
        )

    latency_ms = int((time.perf_counter() - started) * 1000)
    if resp.status_code != 200:
        return ConnectionTestResult(
            reachable=True,
            contract_valid=False,
            status_code=resp.status_code,
            latency_ms=latency_ms,
            message=f"Check URL returned HTTP {resp.status_code} (expected 200).",
        )

    try:
        data = json.loads(resp.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return ConnectionTestResult(
            reachable=True,
            contract_valid=False,
            status_code=resp.status_code,
            latency_ms=latency_ms,
            message="Response body is not valid JSON.",
        )

    if not isinstance(data, dict):
        return ConnectionTestResult(
            reachable=True,
            contract_valid=False,
            status_code=resp.status_code,
            latency_ms=latency_ms,
            message='Expected JSON object {"orders": number, "status": "paid|refunded|none"}.',
        )

    orders = data.get("orders")
    status_val = data.get("status")
    valid_orders = isinstance(orders, int) and not isinstance(orders, bool) and orders >= 0
    valid_status = isinstance(status_val, str) and status_val in ALLOWED_ORDER_STATUSES
    if not valid_orders or not valid_status:
        return ConnectionTestResult(
            reachable=True,
            contract_valid=False,
            status_code=resp.status_code,
            latency_ms=latency_ms,
            sample_response=data,
            message=(
                'Invalid contract. Expected integer "orders" >= 0 and '
                '"status" in ("paid", "refunded", "none").'
            ),
        )

    return ConnectionTestResult(
        reachable=True,
        contract_valid=True,
        status_code=resp.status_code,
        latency_ms=latency_ms,
        sample_response={"orders": orders, "status": status_val},
        message="Check URL responded with a valid contract.",
    )


@router.get("", response_model=PaginatedProjects)
async def list_projects(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    q: str | None = Query(default=None, max_length=100),
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> PaginatedProjects:
    conditions = [Project.user_id == auth.user.id]
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        conditions.append(
            or_(
                Project.name.ilike(pattern),
                Project.domain.ilike(pattern),
                Project.webhook_url.ilike(pattern),
            )
        )

    total = int(await db.scalar(select(func.count(Project.id)).where(*conditions)) or 0)
    total_pages = max(1, math.ceil(total / page_size))
    rows = (
        await db.scalars(
            select(Project)
            .where(*conditions)
            .order_by(Project.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    return PaginatedProjects(
        items=[_to_project_out(p) for p in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("", response_model=ProjectOut, status_code=201)
async def create_project(
    payload: ProjectCreate,
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> ProjectOut:
    settings = get_settings()
    await enforce_project_quota(db, auth.user)
    reject_live_stripe_key(payload.webhook_secret, "webhook secret")
    reject_live_stripe_key(payload.check_token, "check token")
    reject_live_stripe_key(payload.name, "project name")

    _, _, _, norm_webhook = validate_url_syntax(
        payload.webhook_url, allow_local=settings.allow_local_targets
    )
    _, _, _, norm_check = validate_url_syntax(
        payload.check_url, allow_local=settings.allow_local_targets
    )

    project = Project(
        user_id=auth.user.id,
        name=payload.name,
        webhook_url=norm_webhook,
        check_url=norm_check,
        check_token_encrypted=encrypt_secret(payload.check_token),
        check_token_preview=mask_secret(payload.check_token),
        webhook_secret_encrypted=encrypt_secret(payload.webhook_secret),
        webhook_secret_preview=mask_secret(payload.webhook_secret),
        domain=extract_domain(norm_webhook),
        verification_token=generate_verification_token(),
        is_domain_verified=False,
        is_demo=False,
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return _to_project_out(project)


@router.post("/test-connection-preview", response_model=ConnectionTestResult)
async def test_connection_preview(
    payload: TestConnectionPreviewRequest,
    auth: AuthContext = Depends(require_auth),
) -> ConnectionTestResult:
    _ = auth
    reject_live_stripe_key(payload.check_token, "check token")
    return await _probe_check_url(payload.check_url, payload.check_token)


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(
    project_id: str,
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> ProjectOut:
    project = await _get_owned_project(db, auth.user.id, project_id)
    return _to_project_out(project)


@router.patch("/{project_id}", response_model=ProjectOut)
async def update_project(
    project_id: str,
    payload: ProjectUpdate,
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> ProjectOut:
    settings = get_settings()
    project = await _get_owned_project(db, auth.user.id, project_id)
    updates = payload.model_dump(exclude_unset=True)

    if "name" in updates and updates["name"] is not None:
        reject_live_stripe_key(updates["name"], "project name")
        project.name = updates["name"].strip()

    if "webhook_url" in updates and updates["webhook_url"] is not None:
        _, _, _, norm_webhook = validate_url_syntax(
            updates["webhook_url"], allow_local=settings.allow_local_targets
        )
        new_domain = extract_domain(norm_webhook)
        project.webhook_url = norm_webhook
        if new_domain != project.domain:
            project.domain = new_domain
            project.is_domain_verified = False
            project.verified_at = None
            project.verification_token = generate_verification_token()

    if "check_url" in updates and updates["check_url"] is not None:
        _, _, _, norm_check = validate_url_syntax(
            updates["check_url"], allow_local=settings.allow_local_targets
        )
        project.check_url = norm_check

    if "check_token" in updates and updates["check_token"]:
        token_val = updates["check_token"].strip()
        reject_live_stripe_key(token_val, "check token")
        project.check_token_encrypted = encrypt_secret(token_val)
        project.check_token_preview = mask_secret(token_val)

    if "webhook_secret" in updates and updates["webhook_secret"]:
        secret_val = updates["webhook_secret"].strip()
        reject_live_stripe_key(secret_val, "webhook secret")
        project.webhook_secret_encrypted = encrypt_secret(secret_val)
        project.webhook_secret_preview = mask_secret(secret_val)

    await db.commit()
    await db.refresh(project)
    return _to_project_out(project)


@router.delete("/{project_id}", status_code=204)
async def delete_project(
    project_id: str,
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> Response:
    project = await _get_owned_project(db, auth.user.id, project_id)
    await db.delete(project)
    await db.commit()
    return Response(status_code=204)


@router.post("/{project_id}/test-connection", response_model=ConnectionTestResult)
async def test_project_connection(
    project_id: str,
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> ConnectionTestResult:
    project = await _get_owned_project(db, auth.user.id, project_id)
    token = decrypt_secret(project.check_token_encrypted)
    return await _probe_check_url(project.check_url, token)


@router.post("/{project_id}/verify-domain", response_model=DomainVerifyResult)
async def verify_project_domain(
    project_id: str,
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> DomainVerifyResult:
    settings = get_settings()
    project = await _get_owned_project(db, auth.user.id, project_id)
    parsed = urlsplit(project.webhook_url)
    verify_url = f"{parsed.scheme}://{parsed.netloc}{VERIFY_PATH}"

    try:
        resp = await safe_request(
            "GET",
            verify_url,
            headers={"Accept": "text/plain"},
            allow_local=settings.allow_local_targets,
            timeout_seconds=settings.outbound_timeout_seconds,
            max_response_bytes=4096,
        )
    except AppError as exc:
        return DomainVerifyResult(
            verified=False,
            checked_url=verify_url,
            status_code=None,
            message=exc.message,
            project=_to_project_out(project),
        )
    except Exception as exc:
        return DomainVerifyResult(
            verified=False,
            checked_url=verify_url,
            status_code=None,
            message=f"Could not fetch verification file ({type(exc).__name__}).",
            project=_to_project_out(project),
        )

    body_text = resp.body.decode("utf-8", errors="replace")
    lines = [line.strip() for line in body_text.splitlines() if line.strip()]
    matched = resp.status_code == 200 and project.verification_token in lines

    if matched:
        project.is_domain_verified = True
        project.verified_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(project)
        return DomainVerifyResult(
            verified=True,
            checked_url=verify_url,
            status_code=resp.status_code,
            message="Domain ownership verified.",
            project=_to_project_out(project),
        )

    return DomainVerifyResult(
        verified=False,
        checked_url=verify_url,
        status_code=resp.status_code,
        message=(
            f"Expected HTTP 200 containing exact token at {verify_url}. "
            f"Received HTTP {resp.status_code}."
        ),
        project=_to_project_out(project),
    )


@router.post("/{project_id}/rotate-verify-token", response_model=ProjectOut)
async def rotate_verify_token(
    project_id: str,
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> ProjectOut:
    project = await _get_owned_project(db, auth.user.id, project_id)
    project.verification_token = generate_verification_token()
    project.is_domain_verified = False
    project.verified_at = None
    await db.commit()
    await db.refresh(project)
    return _to_project_out(project)
