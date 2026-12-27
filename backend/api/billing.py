"""Stripe test-mode billing: Checkout, Customer Portal, and hardened webhook handler."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.billing_limits import get_usage_summary
from backend.chaos.stripe_events import (
    DEFAULT_SIGNATURE_TOLERANCE_SECONDS,
    verify_stripe_signature,
)
from backend.config import get_settings
from backend.db.models import BillingProcessedEvent, User
from backend.db.session import get_db
from backend.deps import AuthContext, require_auth
from backend.errors import AppError
from backend.security import reject_live_stripe_key

router = APIRouter(prefix="/api/billing", tags=["billing"])

_BILLING_LOCK = asyncio.Lock()


def _require_test_stripe_config() -> tuple[str, str]:
    settings = get_settings()
    if not settings.stripe_secret_key or not settings.stripe_pro_price_id:
        raise AppError(
            code="billing_not_configured",
            message=(
                "Stripe test-mode billing is not configured. Set STRIPE_SECRET_KEY "
                "and STRIPE_PRO_PRICE_ID in environment variables."
            ),
            status_code=400,
        )
    reject_live_stripe_key(settings.stripe_secret_key, "STRIPE_SECRET_KEY")
    return settings.stripe_secret_key, settings.stripe_pro_price_id


@router.get("/status")
async def billing_status(
    auth: AuthContext = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    usage = await get_usage_summary(db, auth.user)
    configured = bool(settings.stripe_secret_key and settings.stripe_pro_price_id)
    return {
        **usage,
        "stripe_configured": configured,
        "has_customer": bool(auth.user.stripe_customer_id),
    }


@router.post("/checkout")
async def create_checkout_session(
    auth: AuthContext = Depends(require_auth),
) -> dict[str, str]:
    secret_key, price_id = _require_test_stripe_config()
    settings = get_settings()
    base = settings.app_base_url.rstrip("/")

    form = {
        "mode": "subscription",
        "line_items[0][price]": price_id,
        "line_items[0][quantity]": "1",
        "success_url": f"{base}/app/billing?status=success",
        "cancel_url": f"{base}/app/billing?status=cancelled",
        "client_reference_id": auth.user.id,
        "metadata[user_id]": auth.user.id,
    }
    if auth.user.stripe_customer_id:
        form["customer"] = auth.user.stripe_customer_id
    else:
        form["customer_email"] = auth.user.email

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            "https://api.stripe.com/v1/checkout/sessions",
            auth=(secret_key, ""),
            data=form,
        )
    if resp.status_code >= 400:
        raise AppError(
            code="stripe_error",
            message="Unable to start Stripe test checkout session.",
            status_code=502,
        )
    data = resp.json()
    return {"checkout_url": str(data["url"])}


@router.post("/portal")
async def create_customer_portal(
    auth: AuthContext = Depends(require_auth),
) -> dict[str, str]:
    secret_key, _ = _require_test_stripe_config()
    if not auth.user.stripe_customer_id:
        raise AppError(
            code="no_stripe_customer",
            message="No Stripe customer record exists yet for this account.",
            status_code=400,
        )
    settings = get_settings()
    base = settings.app_base_url.rstrip("/")

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            "https://api.stripe.com/v1/billing_portal/sessions",
            auth=(secret_key, ""),
            data={
                "customer": auth.user.stripe_customer_id,
                "return_url": f"{base}/app/billing",
            },
        )
    if resp.status_code >= 400:
        raise AppError(
            code="stripe_error",
            message="Unable to open Stripe customer portal.",
            status_code=502,
        )
    return {"portal_url": str(resp.json()["url"])}


@router.post("/webhook")
async def stripe_billing_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Verified, idempotent, out-of-order-safe Stripe test-mode billing webhook."""
    settings = get_settings()
    if not settings.stripe_webhook_secret:
        raise AppError(
            code="billing_webhook_unconfigured",
            message="STRIPE_WEBHOOK_SECRET is not set.",
            status_code=400,
        )

    raw_body = await request.body()
    valid, reason = verify_stripe_signature(
        raw_body,
        request.headers.get("stripe-signature"),
        settings.stripe_webhook_secret,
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

    async with _BILLING_LOCK:
        # Atomic idempotency claim using UNIQUE constraint on event_id.
        if event_id:
            db.add(BillingProcessedEvent(event_id=event_id, event_type=event_type))
            try:
                await db.flush()
            except IntegrityError:
                await db.rollback()
                return {"received": True, "duplicate": True}

        user: User | None = None
        user_id = (
            obj.get("client_reference_id")
            or (obj.get("metadata") or {}).get("user_id")
        )
        customer_id = obj.get("customer")

        if user_id:
            user = await db.get(User, str(user_id))
        if user is None and customer_id:
            user = await db.scalar(
                select(User).where(User.stripe_customer_id == str(customer_id))
            )

        if user is not None:
            # Out-of-order guard: ignore older subscription events.
            if event_created < (user.last_billing_event_created or 0):
                await db.commit()
                return {"received": True, "ignored": "stale_event"}

            if event_type == "checkout.session.completed":
                if customer_id:
                    user.stripe_customer_id = str(customer_id)
                sub_id = obj.get("subscription")
                if sub_id:
                    user.stripe_subscription_id = str(sub_id)
                user.plan = "pro"
                user.last_billing_event_created = event_created
            elif event_type in {
                "customer.subscription.created",
                "customer.subscription.updated",
            }:
                if customer_id:
                    user.stripe_customer_id = str(customer_id)
                sub_status = str(obj.get("status") or "").lower()
                sub_id = obj.get("id") or user.stripe_subscription_id or ""
                user.stripe_subscription_id = str(sub_id)
                user.plan = "pro" if sub_status in {"active", "trialing"} else "free"
                user.last_billing_event_created = event_created
            elif event_type == "customer.subscription.deleted":
                user.plan = "free"
                user.last_billing_event_created = event_created

        await db.commit()

    return {"received": True}
