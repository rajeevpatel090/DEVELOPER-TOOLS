"""Public read-only shared run report endpoint with all secrets removed."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.db.models import ChaosRun
from backend.db.session import get_db
from backend.errors import AppError

router = APIRouter(prefix="/api/share", tags=["share"])


def _safe_headers(headers: dict[str, str]) -> dict[str, str]:
    hidden = {"authorization", "cookie", "x-paychaos-token", "x-api-key", "stripe-signature"}
    return {k: ("[REDACTED]" if k.lower() in hidden else v) for k, v in headers.items()}


@router.get("/{token}")
async def get_shared_report(
    token: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    run = await db.scalar(
        select(ChaosRun)
        .options(
            selectinload(ChaosRun.project),
            selectinload(ChaosRun.findings),
            selectinload(ChaosRun.deliveries),
        )
        .where(ChaosRun.share_token == token, ChaosRun.share_enabled.is_(True))
    )
    if run is None:
        raise AppError(
            code="not_found",
            message="Shared report not found or sharing has been turned off.",
            status_code=404,
        )

    return {
        "project_name": run.project.name if run.project else "PayParakh project",
        "project_is_demo": bool(run.project.is_demo) if run.project else False,
        "mode_snapshot": run.mode_snapshot,
        "status": run.status,
        "score": run.score,
        "passed_count": run.passed_count,
        "total_count": run.total_count,
        "started_at": run.started_at.isoformat(),
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        "findings": [
            {
                "scenario_key": f.scenario_key,
                "title": f.title,
                "pass_rule": f.pass_rule,
                "passed": f.passed,
                "reason": f.reason,
                "evidence": f.evidence,
                "suggested_fix_code": f.suggested_fix_code,
                "orders_observed": f.orders_observed,
                "status_observed": f.status_observed,
                "duration_ms": f.duration_ms,
            }
            for f in run.findings
        ],
        "deliveries": [
            {
                "scenario_key": d.scenario_key,
                "attempt_index": d.attempt_index,
                "label": d.label,
                "event_type": d.event_type,
                "request_headers": _safe_headers(dict(d.request_headers or {})),
                "response_status": d.response_status,
                "latency_ms": d.latency_ms,
                "error": d.error,
            }
            for d in sorted(run.deliveries, key=lambda x: (x.created_at, x.attempt_index))
        ],
    }
