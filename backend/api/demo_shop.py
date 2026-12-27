"""Built-in Demo Shop at /demo-shop (webhook + check endpoints) with buggy & fixed modes."""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.chaos.demo_service import demo_namespace_for_user, ensure_demo_project_for_user
from backend.chaos.stripe_events import (
    DEFAULT_SIGNATURE_TOLERANCE_SECONDS,
    verify_stripe_signature,
)
from backend.db.models import DemoOrder, DemoProcessedEvent, DemoShopConfig, Project
from backend.db.session import get_db
from backend.deps import AuthContext, require_auth
from backend.errors import AppError
from backend.security import constant_time_equals, decrypt_secret

router = APIRouter(tags=["demo-shop"])

_NS_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
_NS_LOCKS: dict[str, asyncio.Lock] = {}


def _get_lock(ns: str) -> asyncio.Lock:
    lock = _NS_LOCKS.get(ns)
    if lock is None:
        lock = asyncio.Lock()
        _NS_LOCKS[ns] = lock
    return lock


async def _find_demo_project_for_ns(db: AsyncSession, ns: str) -> tuple[Project | None, str]:
    """Resolve user-owned demo project and active mode from namespace."""
    if ns.startswith("demo-user-"):
        user_id = ns.removeprefix("demo-user-")
        proj = await db.scalar(
            select(Project).where(Project.user_id == user_id, Project.is_demo.is_(True))
        )
        cfg = await db.scalar(select(DemoShopConfig).where(DemoShopConfig.user_id == user_id))
        return proj, (cfg.mode if cfg else "buggy")
    return None, "buggy"


def _validate_ns(ns: str) -> str:
    if not _NS_RE.match(ns):
        raise AppError(code="invalid_namespace", message="Invalid demo namespace.", status_code=400)
    return ns


class DemoModeUpdate(BaseModel):
    mode: str = Field(pattern="^(buggy|fixed)$")


@router.get("/demo-shop/check")
async def demo_shop_check(
    request: Request,
    payment_intent: str = Query(..., min_length=1, max_length=120),
    ns: str = Query(default="default", max_length=80),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Check URL contract: GET /demo-shop/check?payment_intent={id} with X-PayChaos-Token."""
    clean_ns = _validate_ns(ns)
    proj, _ = await _find_demo_project_for_ns(db, clean_ns)
    if proj is not None:
        provided = request.headers.get("x-paychaos-token")
        expected = decrypt_secret(proj.check_token_encrypted)
        if not constant_time_equals(provided, expected):
            raise AppError(
                code="unauthorized", message="Invalid X-PayChaos-Token.", status_code=401
            )

    orders = (
        await db.scalars(
            select(DemoOrder)
            .where(
                DemoOrder.namespace == clean_ns,
                DemoOrder.payment_intent_id == payment_intent,
            )
            .order_by(DemoOrder.updated_at.desc())
        )
    ).all()

    if not orders:
        return {"orders": 0, "status": "none"}

    # In buggy mode multiple rows can exist; report count and latest status.
    # If any order in fixed mode was marked refunded, status is refunded.
    latest_status = orders[0].status
    return {"orders": len(orders), "status": latest_status}


@router.post("/demo-shop/webhook")
async def demo_shop_webhook(
    request: Request,
    ns: str = Query(default="default", max_length=80),
    mode: str | None = Query(default=None, pattern="^(buggy|fixed)$"),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Demo shop webhook endpoint supporting 'buggy' and 'fixed' modes."""
    clean_ns = _validate_ns(ns)
    raw_body = await request.body()
    proj, configured_mode = await _find_demo_project_for_ns(db, clean_ns)
    active_mode = mode or configured_mode

    if active_mode == "fixed":
        if proj is None:
            raise AppError(
                code="bad_request",
                message="Demo project not found for namespace.",
                status_code=400,
            )
        secret = decrypt_secret(proj.webhook_secret_encrypted)
        valid, reason = verify_stripe_signature(
            raw_body,
            request.headers.get("stripe-signature"),
            secret,
            tolerance_seconds=DEFAULT_SIGNATURE_TOLERANCE_SECONDS,
        )
        if not valid:
            raise AppError(code="invalid_signature", message=reason, status_code=400)

    try:
        event = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AppError(
            code="invalid_json", message="Invalid JSON payload.", status_code=400
        ) from exc

    if not isinstance(event, dict) or "type" not in event:
        raise AppError(code="invalid_event", message="Malformed Stripe event.", status_code=400)

    event_id = str(event.get("id") or "")
    event_type = str(event.get("type") or "")
    event_created = int(event.get("created") or 0)
    obj = (event.get("data") or {}).get("object") or {}

    if event_type == "payment_intent.succeeded":
        pi_id = str(obj.get("id") or "")
        amount_cents = int(obj.get("amount") or 0)
    elif event_type == "charge.refunded":
        pi_id = str(obj.get("payment_intent") or "")
        amount_cents = int(obj.get("amount_refunded") or obj.get("amount") or 0)
    else:
        return {"received": True, "ignored": True}

    if not pi_id:
        raise AppError(code="invalid_event", message="Missing payment_intent ID.", status_code=400)

    if active_mode == "buggy":
        # Deliberate bugs:
        # 1. No signature verification or timestamp tolerance.
        # 2. Inserts a brand-new order on every payment_intent.succeeded (no event_id dedup).
        # 3. Overwrites refunded status back to paid if success arrives late.
        if event_type == "payment_intent.succeeded":
            existing = await db.scalar(
                select(DemoOrder).where(
                    DemoOrder.namespace == clean_ns,
                    DemoOrder.payment_intent_id == pi_id,
                )
            )
            if existing is not None and existing.status == "refunded":
                existing.status = "paid"
            else:
                db.add(
                    DemoOrder(
                        namespace=clean_ns,
                        payment_intent_id=pi_id,
                        status="paid",
                        amount_cents=amount_cents,
                        last_event_created=event_created,
                    )
                )
        elif event_type == "charge.refunded":
            existing = await db.scalar(
                select(DemoOrder).where(
                    DemoOrder.namespace == clean_ns,
                    DemoOrder.payment_intent_id == pi_id,
                )
            )
            if existing is None:
                db.add(
                    DemoOrder(
                        namespace=clean_ns,
                        payment_intent_id=pi_id,
                        status="refunded",
                        amount_cents=amount_cents,
                        last_event_created=event_created,
                    )
                )
            else:
                existing.status = "refunded"
        await db.commit()
        return {"received": True, "mode": "buggy"}

    # FIXED mode: atomic UNIQUE event_id claim + out-of-order safe refund handling.
    async with _get_lock(clean_ns):
        if event_id:
            db.add(DemoProcessedEvent(namespace=clean_ns, event_id=event_id))
            try:
                await db.flush()
            except IntegrityError:
                await db.rollback()
                return {"received": True, "mode": "fixed", "duplicate": True}

        existing = await db.scalar(
            select(DemoOrder).where(
                DemoOrder.namespace == clean_ns,
                DemoOrder.payment_intent_id == pi_id,
            )
        )
        if event_type == "charge.refunded":
            if existing is None:
                db.add(
                    DemoOrder(
                        namespace=clean_ns,
                        payment_intent_id=pi_id,
                        status="refunded",
                        amount_cents=amount_cents,
                        last_event_created=event_created,
                    )
                )
            else:
                existing.status = "refunded"
                existing.last_event_created = max(existing.last_event_created, event_created)
        elif event_type == "payment_intent.succeeded":
            if existing is None:
                db.add(
                    DemoOrder(
                        namespace=clean_ns,
                        payment_intent_id=pi_id,
                        status="paid",
                        amount_cents=amount_cents,
                        last_event_created=event_created,
                    )
                )
            elif existing.status != "refunded":
                existing.status = "paid"
                existing.last_event_created = max(existing.last_event_created, event_created)
        await db.commit()

    return {"received": True, "mode": "fixed"}


@router.get("/api/demo-shop")
async def get_demo_shop_status(
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    proj = await ensure_demo_project_for_user(db, auth.user.id)
    cfg = await db.scalar(select(DemoShopConfig).where(DemoShopConfig.user_id == auth.user.id))
    ns = demo_namespace_for_user(auth.user.id)
    orders = (
        await db.scalars(
            select(DemoOrder)
            .where(DemoOrder.namespace == ns)
            .order_by(DemoOrder.updated_at.desc())
            .limit(50)
        )
    ).all()
    return {
        "project_id": proj.id,
        "mode": cfg.mode if cfg else "buggy",
        "webhook_url": "/demo-shop/webhook",
        "check_url": "/demo-shop/check",
        "order_count": len(orders),
        "orders": [
            {
                "id": o.id,
                "payment_intent_id": o.payment_intent_id,
                "status": o.status,
                "amount_cents": o.amount_cents,
                "created_at": o.created_at,
            }
            for o in orders
        ],
    }


@router.patch("/api/demo-shop/mode")
async def set_demo_shop_mode(
    payload: DemoModeUpdate,
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    await ensure_demo_project_for_user(db, auth.user.id)
    cfg = await db.scalar(select(DemoShopConfig).where(DemoShopConfig.user_id == auth.user.id))
    if cfg is None:
        cfg = DemoShopConfig(user_id=auth.user.id, mode=payload.mode)
        db.add(cfg)
    else:
        cfg.mode = payload.mode
    await db.commit()
    return {"mode": payload.mode}


@router.post("/api/demo-shop/reset")
async def reset_demo_shop_orders(
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, bool]:
    ns = demo_namespace_for_user(auth.user.id)
    await db.execute(delete(DemoOrder).where(DemoOrder.namespace == ns))
    await db.execute(delete(DemoProcessedEvent).where(DemoProcessedEvent.namespace == ns))
    await db.commit()
    return {"reset": True}
