"""Authenticated API for starting, listing, and inspecting chaos runs."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.chaos.runner import start_chaos_run
from backend.chaos.scenarios import SCENARIOS
from backend.db.models import ChaosRun, Project
from backend.db.session import get_db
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
        error_message=run.error_message,
        started_at=run.started_at,
        finished_at=run.finished_at,
        created_at=run.created_at,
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
