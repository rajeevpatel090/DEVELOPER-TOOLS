"""Authenticated API for starting, streaming (SSE), comparing, sharing, and reading runs."""

from __future__ import annotations

import asyncio
import json
import math
import secrets
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.billing_limits import enforce_run_quota
from backend.chaos.demo_service import ensure_demo_project_for_user
from backend.chaos.runner import start_chaos_run
from backend.chaos.scenarios import SCENARIOS
from backend.db.models import ChaosRun, Project
from backend.db.session import get_db, get_session_factory
from backend.deps import AuthContext, require_auth
from backend.errors import AppError

router = APIRouter(prefix="/api/runs", tags=["runs"])


class RunCreateRequest(BaseModel):
    project_id: str
    scenario_keys: list[str] | None = None


class ScenarioInfoOut(BaseModel):
    key: str
    title: str
    pass_rule: str
    description: str


class DeliveryOut(BaseModel):
    id: str
    scenario_key: str
    attempt_index: int
    label: str
    event_id: str | None
    event_type: str
    request_url: str
    request_headers: dict[str, str]
    request_body: str
    response_status: int | None
    response_body: str
    latency_ms: int | None
    error: str | None
    created_at: datetime


class FindingOut(BaseModel):
    id: str
    scenario_key: str
    title: str
    pass_rule: str
    passed: bool
    reason: str
    evidence: dict[str, Any]
    suggested_fix_code: str
    orders_observed: int | None
    status_observed: str | None
    duration_ms: int
    created_at: datetime


class RunSummaryOut(BaseModel):
    id: str
    project_id: str
    project_name: str
    project_is_demo: bool
    mode_snapshot: str | None
    status: str
    selected_scenarios: list[str]
    passed_count: int
    total_count: int
    score: int | None
    share_enabled: bool
    share_token: str | None
    error_message: str | None
    started_at: datetime
    finished_at: datetime | None
    created_at: datetime


class RunDetailOut(RunSummaryOut):
    findings: list[FindingOut]
    deliveries: list[DeliveryOut]


class PaginatedRuns(BaseModel):
    items: list[RunSummaryOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class ShareToggleRequest(BaseModel):
    enabled: bool


def _to_summary(run: ChaosRun) -> RunSummaryOut:
    proj = run.project
    return RunSummaryOut(
        id=run.id,
        project_id=run.project_id,
        project_name=proj.name if proj else "Deleted project",
        project_is_demo=bool(proj.is_demo) if proj else False,
        mode_snapshot=run.mode_snapshot,
        status=run.status,
        selected_scenarios=list(run.selected_scenarios or []),
        passed_count=run.passed_count,
        total_count=run.total_count,
        score=run.score,
        share_enabled=bool(run.share_enabled),
        share_token=run.share_token if run.share_enabled else None,
        error_message=run.error_message,
        started_at=run.started_at,
        finished_at=run.finished_at,
        created_at=run.created_at,
    )


def _to_detail(run: ChaosRun) -> RunDetailOut:
    summary = _to_summary(run)
    return RunDetailOut(
        **summary.model_dump(),
        findings=[
            FindingOut(
                id=f.id,
                scenario_key=f.scenario_key,
                title=f.title,
                pass_rule=f.pass_rule,
                passed=f.passed,
                reason=f.reason,
                evidence=dict(f.evidence or {}),
                suggested_fix_code=f.suggested_fix_code,
                orders_observed=f.orders_observed,
                status_observed=f.status_observed,
                duration_ms=f.duration_ms,
                created_at=f.created_at,
            )
            for f in run.findings
        ],
        deliveries=[
            DeliveryOut(
                id=d.id,
                scenario_key=d.scenario_key,
                attempt_index=d.attempt_index,
                label=d.label,
                event_id=d.event_id,
                event_type=d.event_type,
                request_url=d.request_url,
                request_headers=dict(d.request_headers or {}),
                request_body=d.request_body,
                response_status=d.response_status,
                response_body=d.response_body,
                latency_ms=d.latency_ms,
                error=d.error,
                created_at=d.created_at,
            )
            for d in sorted(run.deliveries, key=lambda x: (x.created_at, x.attempt_index))
        ],
    )


@router.get("/scenarios", response_model=list[ScenarioInfoOut])
async def list_scenarios() -> list[ScenarioInfoOut]:
    return [
        ScenarioInfoOut(
            key=s.key,
            title=s.title,
            pass_rule=s.pass_rule,
            description=s.description,
        )
        for s in SCENARIOS
    ]


@router.get("/dashboard")
async def get_dashboard(
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    demo_project = await ensure_demo_project_for_user(db, auth.user.id)
    projects_count = int(
        await db.scalar(select(func.count(Project.id)).where(Project.user_id == auth.user.id)) or 0
    )
    verified_count = int(
        await db.scalar(
            select(func.count(Project.id)).where(
                Project.user_id == auth.user.id, Project.is_domain_verified.is_(True)
            )
        )
        or 0
    )
    total_runs = int(
        await db.scalar(select(func.count(ChaosRun.id)).where(ChaosRun.user_id == auth.user.id))
        or 0
    )
    recent_rows = (
        await db.scalars(
            select(ChaosRun)
            .options(selectinload(ChaosRun.project))
            .where(ChaosRun.user_id == auth.user.id)
            .order_by(ChaosRun.created_at.desc())
            .limit(8)
        )
    ).all()
    trend_rows = (
        await db.scalars(
            select(ChaosRun)
            .where(
                ChaosRun.user_id == auth.user.id,
                ChaosRun.status == "completed",
                ChaosRun.score.is_not(None),
            )
            .order_by(ChaosRun.created_at.desc())
            .limit(12)
        )
    ).all()
    trend_rows = list(reversed(trend_rows))

    return {
        "projects_count": projects_count,
        "verified_count": verified_count,
        "total_runs": total_runs,
        "demo_project_id": demo_project.id,
        "plan": auth.user.plan,
        "recent_runs": [_to_summary(r).model_dump(mode="json") for r in recent_rows],
        "score_trend": [
            {
                "run_id": r.id,
                "score": r.score,
                "mode_snapshot": r.mode_snapshot,
                "created_at": r.created_at.isoformat(),
            }
            for r in trend_rows
        ],
    }


@router.get("/compare")
async def compare_runs(
    base: str = Query(..., max_length=36),
    target: str = Query(..., max_length=36),
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    rows = (
        await db.scalars(
            select(ChaosRun)
            .options(selectinload(ChaosRun.project), selectinload(ChaosRun.findings))
            .where(ChaosRun.id.in_([base, target]), ChaosRun.user_id == auth.user.id)
        )
    ).all()
    by_id = {r.id: r for r in rows}
    if base not in by_id or target not in by_id:
        raise AppError(
            code="not_found",
            message="One or both runs were not found.",
            status_code=404,
        )
    run_a = by_id[base]
    run_b = by_id[target]
    fa = {f.scenario_key: f for f in run_a.findings}
    fb = {f.scenario_key: f for f in run_b.findings}
    keys = list(dict.fromkeys(list(fa.keys()) + list(fb.keys())))

    diffs = []
    for k in keys:
        a = fa.get(k)
        b = fb.get(k)
        diffs.append(
            {
                "scenario_key": k,
                "title": (b.title if b else a.title) if (a or b) else k,
                "pass_rule": (b.pass_rule if b else a.pass_rule) if (a or b) else "",
                "base_passed": a.passed if a else None,
                "target_passed": b.passed if b else None,
                "base_orders": a.orders_observed if a else None,
                "target_orders": b.orders_observed if b else None,
                "base_status": a.status_observed if a else None,
                "target_status": b.status_observed if b else None,
                "base_reason": a.reason if a else None,
                "target_reason": b.reason if b else None,
            }
        )

    score_delta = None
    if run_a.score is not None and run_b.score is not None:
        score_delta = run_b.score - run_a.score

    return {
        "base": _to_summary(run_a).model_dump(mode="json"),
        "target": _to_summary(run_b).model_dump(mode="json"),
        "score_delta": score_delta,
        "scenarios": diffs,
    }


@router.get("", response_model=PaginatedRuns)
async def list_runs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    project_id: str | None = Query(default=None, max_length=36),
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> PaginatedRuns:
    conditions = [ChaosRun.user_id == auth.user.id]
    if project_id:
        conditions.append(ChaosRun.project_id == project_id)

    total = int(await db.scalar(select(func.count(ChaosRun.id)).where(*conditions)) or 0)
    total_pages = max(1, math.ceil(total / page_size))
    rows = (
        await db.scalars(
            select(ChaosRun)
            .options(selectinload(ChaosRun.project))
            .where(*conditions)
            .order_by(ChaosRun.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    return PaginatedRuns(
        items=[_to_summary(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("", response_model=RunSummaryOut, status_code=202)
async def create_run(
    payload: RunCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> RunSummaryOut:
    project = await db.scalar(
        select(Project).where(
            Project.id == payload.project_id,
            Project.user_id == auth.user.id,
        )
    )
    if project is None:
        raise AppError(code="not_found", message="Project not found.", status_code=404)
    await enforce_run_quota(db, auth.user, project)

    run = await start_chaos_run(
        request.app,
        user_id=auth.user.id,
        project=project,
        scenario_keys=payload.scenario_keys,
    )
    hydrated = await db.scalar(
        select(ChaosRun).options(selectinload(ChaosRun.project)).where(ChaosRun.id == run.id)
    )
    assert hydrated is not None
    return _to_summary(hydrated)


@router.get("/{run_id}", response_model=RunDetailOut)
async def get_run_detail(
    run_id: str,
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> RunDetailOut:
    run = await db.scalar(
        select(ChaosRun)
        .options(
            selectinload(ChaosRun.project),
            selectinload(ChaosRun.findings),
            selectinload(ChaosRun.deliveries),
        )
        .where(ChaosRun.id == run_id, ChaosRun.user_id == auth.user.id)
    )
    if run is None:
        raise AppError(code="not_found", message="Run not found.", status_code=404)
    return _to_detail(run)


@router.get("/{run_id}/stream")
async def stream_run_events(
    run_id: str,
    request: Request,
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    exists = await db.scalar(
        select(ChaosRun.id).where(ChaosRun.id == run_id, ChaosRun.user_id == auth.user.id)
    )
    if exists is None:
        raise AppError(code="not_found", message="Run not found.", status_code=404)

    factory = get_session_factory()

    async def event_generator() -> AsyncIterator[str]:
        last_signature = ""
        for _ in range(400):
            if await request.is_disconnected():
                break
            async with factory() as session:
                run = await session.scalar(
                    select(ChaosRun)
                    .options(
                        selectinload(ChaosRun.project),
                        selectinload(ChaosRun.findings),
                        selectinload(ChaosRun.deliveries),
                    )
                    .where(ChaosRun.id == run_id, ChaosRun.user_id == auth.user.id)
                )
                if run is None:
                    break
                payload = _to_detail(run).model_dump(mode="json")
                sig = f"{run.status}:{len(run.findings)}:{len(run.deliveries)}:{run.score}"
                if sig != last_signature:
                    last_signature = sig
                    event_name = "complete" if run.status != "running" else "snapshot"
                    yield f"event: {event_name}\ndata: {json.dumps(payload)}\n\n"
                if run.status != "running":
                    break
            await asyncio.sleep(0.15)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/{run_id}/share")
async def update_share_link(
    run_id: str,
    payload: ShareToggleRequest,
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    run = await db.scalar(
        select(ChaosRun).where(ChaosRun.id == run_id, ChaosRun.user_id == auth.user.id)
    )
    if run is None:
        raise AppError(code="not_found", message="Run not found.", status_code=404)

    if payload.enabled:
        if not run.share_token:
            run.share_token = secrets.token_urlsafe(24)
        run.share_enabled = True
    else:
        run.share_enabled = False
        run.share_token = None
    await db.commit()
    return {
        "share_enabled": run.share_enabled,
        "share_token": run.share_token,
        "share_path": f"/share/{run.share_token}" if run.share_token else None,
    }
