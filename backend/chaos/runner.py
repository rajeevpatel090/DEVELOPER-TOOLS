"""Async chaos runner saving every delivery, finding, and overall score."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import UTC, datetime
from urllib.parse import urlencode, urlsplit, urlunsplit

import httpx
from fastapi import FastAPI
from sqlalchemy import select, update

from backend.chaos.demo_service import demo_namespace_for_user
from backend.chaos.scenarios import (
    SCENARIO_MAP,
    SCENARIOS,
    CheckResult,
    DeliveryLog,
    run_scenario,
)
from backend.config import get_settings
from backend.db.models import ChaosRun, Delivery, DemoShopConfig, Finding, Project
from backend.db.session import get_session_factory
from backend.errors import AppError
from backend.security import decrypt_secret
from backend.security_ssrf import safe_request

logger = logging.getLogger(__name__)

_ACTIVE_TASKS: dict[str, asyncio.Task[None]] = {}


def _truncate(data: bytes, max_bytes: int) -> str:
    if len(data) <= max_bytes:
        return data.decode("utf-8", errors="replace")
    clipped = data[:max_bytes].decode("utf-8", errors="replace")
    return f"{clipped}\n... [truncated {len(data) - max_bytes} bytes]"


def _sanitize_headers(headers: dict[str, str]) -> dict[str, str]:
    clean: dict[str, str] = {}
    for k, v in headers.items():
        if k.lower() in {"authorization", "cookie", "x-paychaos-token", "x-api-key"}:
            clean[k] = "[REDACTED]"
        else:
            clean[k] = v
    return clean


def _append_query(url: str, params: dict[str, str]) -> str:
    parsed = urlsplit(url)
    extra = urlencode(params)
    next_query = f"{parsed.query}&{extra}" if parsed.query else extra
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", next_query, ""))


async def mark_interrupted_runs_on_startup() -> int:
    """Mark any run still marked 'running' at restart as 'interrupted'."""
    factory = get_session_factory()
    async with factory() as session:
        res = await session.execute(
            update(ChaosRun)
            .where(ChaosRun.status == "running")
            .values(
                status="interrupted",
                finished_at=datetime.now(UTC),
                error_message="Server restarted while run was in progress.",
            )
        )
        await session.commit()
        count = res.rowcount or 0
    if count:
        logger.warning("Marked %d in-flight run(s) as interrupted on startup.", count)
    return count


async def _execute_run(run_id: str, app: FastAPI) -> None:
    settings = get_settings()
    factory = get_session_factory()
    demo_client: httpx.AsyncClient | None = None

    try:
        async with factory() as session:
            run = await session.get(ChaosRun, run_id)
            if run is None:
                return
            project = await session.get(Project, run.project_id)
            if project is None:
                run.status = "failed"
                run.error_message = "Project no longer exists."
                run.finished_at = datetime.now(UTC)
                await session.commit()
                return
            selected = list(run.selected_scenarios)
            is_demo = project.is_demo
            webhook_url = project.webhook_url
            check_url = project.check_url
            webhook_secret = decrypt_secret(project.webhook_secret_encrypted)
            check_token = decrypt_secret(project.check_token_encrypted)
            owner_id = project.user_id
            mode_snapshot = run.mode_snapshot

        if is_demo:
            demo_client = httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://demo.internal",
                timeout=httpx.Timeout(settings.outbound_timeout_seconds),
            )
            demo_ns = demo_namespace_for_user(owner_id)
            target_webhook_url = _append_query(
                webhook_url, {"ns": demo_ns, **({"mode": mode_snapshot} if mode_snapshot else {})}
            )
            target_check_base = _append_query(check_url, {"ns": demo_ns})
        else:
            target_webhook_url = webhook_url
            target_check_base = check_url

        async def send_delivery(
            attempt_index: int,
            label: str,
            raw_body: bytes,
            headers: dict[str, str],
            event_type: str,
            event_id: str | None,
        ) -> DeliveryLog:
            started = time.perf_counter()
            status_code: int | None = None
            resp_body = ""
            error: str | None = None
            try:
                if is_demo and demo_client is not None:
                    resp = await demo_client.post(
                        target_webhook_url, content=raw_body, headers=headers
                    )
                    status_code = resp.status_code
                    resp_body = _truncate(resp.content, settings.max_response_bytes)
                else:
                    safe_resp = await safe_request(
                        "POST",
                        target_webhook_url,
                        headers=headers,
                        content=raw_body,
                        allow_local=settings.allow_local_targets,
                        timeout_seconds=settings.outbound_timeout_seconds,
                        max_response_bytes=settings.max_response_bytes,
                    )
                    status_code = safe_resp.status_code
                    resp_body = _truncate(safe_resp.body, settings.max_response_bytes)
            except AppError as exc:
                error = exc.message
            except httpx.TimeoutException:
                error = f"Request timed out after {settings.outbound_timeout_seconds:.0f}s."
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"

            latency_ms = int((time.perf_counter() - started) * 1000)
            return DeliveryLog(
                attempt_index=attempt_index,
                label=label,
                event_id=event_id,
                event_type=event_type,
                request_url=webhook_url,
                request_headers=_sanitize_headers(headers),
                request_body=_truncate(raw_body, settings.max_response_bytes),
                response_status=status_code,
                response_body=resp_body,
                latency_ms=latency_ms,
                error=error,
            )

        async def check_state(payment_intent_id: str) -> CheckResult:
            probe_url = _append_query(target_check_base, {"payment_intent": payment_intent_id})
            req_headers = {"X-PayChaos-Token": check_token, "Accept": "application/json"}
            try:
                if is_demo and demo_client is not None:
                    resp = await demo_client.get(probe_url, headers=req_headers)
                    status_code = resp.status_code
                    body_bytes = resp.content
                else:
                    safe_resp = await safe_request(
                        "GET",
                        probe_url,
                        headers=req_headers,
                        allow_local=settings.allow_local_targets,
                        timeout_seconds=settings.outbound_timeout_seconds,
                        max_response_bytes=settings.max_response_bytes,
                    )
                    status_code = safe_resp.status_code
                    body_bytes = safe_resp.body
                if status_code != 200:
                    return CheckResult(None, None, None, f"Check URL returned HTTP {status_code}.")
                data = json.loads(body_bytes.decode("utf-8"))
                orders = data.get("orders")
                status_val = data.get("status")
                return CheckResult(
                    orders=orders if isinstance(orders, int) else None,
                    status=str(status_val) if isinstance(status_val, str) else None,
                    raw=data if isinstance(data, dict) else None,
                )
            except Exception as exc:
                return CheckResult(None, None, None, str(exc))

        passed_count = 0
        for key in selected:
            result = await run_scenario(
                key,
                secret=webhook_secret,
                send=send_delivery,
                check=check_state,
            )
            if result.passed:
                passed_count += 1

            async with factory() as session:
                for d in result.deliveries:
                    session.add(
                        Delivery(
                            run_id=run_id,
                            scenario_key=d.event_type if False else key,
                            attempt_index=d.attempt_index,
                            label=d.label,
                            event_id=d.event_id,
                            event_type=d.event_type,
                            request_url=d.request_url,
                            request_headers=d.request_headers,
                            request_body=d.request_body,
                            response_status=d.response_status,
                            response_body=d.response_body,
                            latency_ms=d.latency_ms,
                            error=d.error,
                        )
                    )
                session.add(
                    Finding(
                        run_id=run_id,
                        scenario_key=result.scenario_key,
                        title=result.title,
                        pass_rule=result.pass_rule,
                        passed=result.passed,
                        reason=result.reason,
                        evidence=result.evidence,
                        suggested_fix_code=result.suggested_fix_code,
                        orders_observed=result.orders_observed,
                        status_observed=result.status_observed,
                        duration_ms=result.duration_ms,
                    )
                )
                run_row = await session.get(ChaosRun, run_id)
                if run_row is not None:
                    run_row.passed_count = passed_count
                await session.commit()

        total_count = len(selected)
        score = round((passed_count / total_count) * 100) if total_count > 0 else 0
        async with factory() as session:
            run_row = await session.get(ChaosRun, run_id)
            if run_row is not None:
                run_row.status = "completed"
                run_row.passed_count = passed_count
                run_row.total_count = total_count
                run_row.score = score
                run_row.finished_at = datetime.now(UTC)
                await session.commit()

    except asyncio.CancelledError:
        async with factory() as session:
            run_row = await session.get(ChaosRun, run_id)
            if run_row is not None:
                run_row.status = "interrupted"
                run_row.finished_at = datetime.now(UTC)
                run_row.error_message = "Run cancelled during shutdown."
                await session.commit()
        raise
    except Exception as exc:
        logger.exception("Chaos run %s failed: %s", run_id, type(exc).__name__)
        async with factory() as session:
            run_row = await session.get(ChaosRun, run_id)
            if run_row is not None:
                run_row.status = "failed"
                run_row.error_message = f"Runner error: {type(exc).__name__}."
                run_row.finished_at = datetime.now(UTC)
                await session.commit()
    finally:
        if demo_client is not None:
            await demo_client.aclose()
        _ACTIVE_TASKS.pop(run_id, None)


async def start_chaos_run(
    app: FastAPI,
    *,
    user_id: str,
    project: Project,
    scenario_keys: list[str] | None,
) -> ChaosRun:
    if not project.is_demo and not project.is_domain_verified:
        raise AppError(
            code="domain_not_verified",
            message=(
                "Verify domain ownership at /.well-known/paychaos-verify.txt before running tests."
            ),
            status_code=400,
        )

    valid_all = [s.key for s in SCENARIOS]
    if not scenario_keys:
        chosen = valid_all
    else:
        chosen = []
        seen: set[str] = set()
        for key in scenario_keys:
            if key not in SCENARIO_MAP:
                raise AppError(
                    code="invalid_scenario",
                    message=f"Unknown scenario key: {key}",
                    status_code=400,
                )
            if key not in seen:
                chosen.append(key)
                seen.add(key)
        if not chosen:
            chosen = valid_all

    factory = get_session_factory()
    async with factory() as session:
        mode_snapshot: str | None = None
        if project.is_demo:
            cfg = await session.scalar(
                select(DemoShopConfig).where(DemoShopConfig.user_id == user_id)
            )
            mode_snapshot = cfg.mode if cfg else "buggy"

        run = ChaosRun(
            user_id=user_id,
            project_id=project.id,
            mode_snapshot=mode_snapshot,
            status="running",
            selected_scenarios=chosen,
            passed_count=0,
            total_count=len(chosen),
            score=None,
        )
        session.add(run)
        await session.commit()
        await session.refresh(run)

    task = asyncio.create_task(_execute_run(run.id, app), name=f"chaos-run-{run.id}")
    _ACTIVE_TASKS[run.id] = task
    return run


async def shutdown_chaos_tasks() -> None:
    tasks = list(_ACTIVE_TASKS.values())
    for task in tasks:
        if not task.done():
            task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)
