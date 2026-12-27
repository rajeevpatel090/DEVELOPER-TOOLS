"""Stripe-format event builder and HMAC-SHA256 signature helper."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from typing import Any

STRIPE_API_VERSION = "2024-12-18.acacia"
DEFAULT_SIGNATURE_TOLERANCE_SECONDS = 300


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(10)}"


def compute_v1_signature(raw_body: bytes, secret: str, timestamp: int) -> str:
    """Compute hex HMAC-SHA256(secret, '<t>.<raw body>')."""
    signed_payload = f"{timestamp}.".encode() + raw_body
    return hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()


def sign_stripe_payload(
    raw_body: bytes,
    secret: str,
    timestamp: int | None = None,
) -> tuple[str, int]:
    """Return ``('t=<unix>,v1=<hex>', unix_timestamp)``."""
    ts = int(time.time()) if timestamp is None else int(timestamp)
    digest = compute_v1_signature(raw_body, secret, ts)
    return f"t={ts},v1={digest}", ts


def verify_stripe_signature(
    raw_body: bytes,
    signature_header: str | None,
    secret: str,
    tolerance_seconds: int = DEFAULT_SIGNATURE_TOLERANCE_SECONDS,
    now_timestamp: int | None = None,
) -> tuple[bool, str]:
    """Verify Stripe-Signature header using constant-time HMAC compare and tolerance check."""
    if not signature_header:
        return False, "Missing Stripe-Signature header."

    timestamp: int | None = None
    v1_signatures: list[str] = []
    for item in signature_header.split(","):
        part = item.strip()
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        if k == "t":
            try:
                timestamp = int(v)
            except ValueError:
                return False, "Invalid timestamp in Stripe-Signature header."
        elif k == "v1":
            v1_signatures.append(v.strip())

    if timestamp is None or not v1_signatures:
        return False, "Malformed Stripe-Signature header."

    expected = compute_v1_signature(raw_body, secret, timestamp)
    if not any(hmac.compare_digest(expected, sig) for sig in v1_signatures):
        return False, "Signature mismatch."

    now_ts = int(time.time()) if now_timestamp is None else int(now_timestamp)
    if abs(now_ts - timestamp) > tolerance_seconds:
        return False, f"Timestamp outside {tolerance_seconds}s tolerance window."

    return True, "Valid signature."


def serialize_event(event: dict[str, Any]) -> bytes:
    return json.dumps(event, separators=(",", ":")).encode("utf-8")


def build_payment_intent_succeeded(
    *,
    payment_intent_id: str | None = None,
    event_id: str | None = None,
    amount_cents: int = 2900,
    currency: str = "usd",
    created: int | None = None,
) -> dict[str, Any]:
    pi_id = payment_intent_id or new_id("pi")
    ts = int(time.time()) if created is None else int(created)
    return {
        "id": event_id or new_id("evt"),
        "object": "event",
        "api_version": STRIPE_API_VERSION,
        "created": ts,
        "type": "payment_intent.succeeded",
        "livemode": False,
        "pending_webhooks": 1,
        "data": {
            "object": {
                "id": pi_id,
                "object": "payment_intent",
                "amount": amount_cents,
                "amount_received": amount_cents,
                "currency": currency.lower(),
                "status": "succeeded",
                "metadata": {"source": "payparakh", "demo": "true"},
            }
        },
    }


def build_charge_refunded(
    *,
    payment_intent_id: str,
    event_id: str | None = None,
    amount_cents: int = 2900,
    currency: str = "usd",
    created: int | None = None,
) -> dict[str, Any]:
    ts = int(time.time()) if created is None else int(created)
    return {
        "id": event_id or new_id("evt"),
        "object": "event",
        "api_version": STRIPE_API_VERSION,
        "created": ts,
        "type": "charge.refunded",
        "livemode": False,
        "pending_webhooks": 1,
        "data": {
            "object": {
                "id": new_id("ch"),
                "object": "charge",
                "payment_intent": payment_intent_id,
                "amount": amount_cents,
                "amount_refunded": amount_cents,
                "currency": currency.lower(),
                "refunded": True,
                "status": "succeeded",
                "metadata": {"source": "payparakh", "demo": "true"},
            }
        },
    }
