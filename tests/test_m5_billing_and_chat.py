"""Tests for M5: plan quotas, billing webhook chaos resilience, and safe AI chat assistant."""

from __future__ import annotations

import asyncio
import json
import time

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from backend.api.chat import chat_rate_limiter
from backend.chaos.stripe_events import sign_stripe_payload
from backend.config import get_settings
from backend.db.models import BillingProcessedEvent, ChatMessage, User
from backend.db.session import get_session_factory


async def _signup(client: AsyncClient, email: str) -> tuple[str, str]:
    resp = await client.post(
        "/api/auth/signup",
        json={"name": "M5 User", "email": email, "password": "strongpassword123"},
    )
    assert resp.status_code == 201
    data = resp.json()
    return str(data["user"]["id"]), str(data["csrf_token"])


async def test_free_plan_enforces_one_external_project_quota(client: AsyncClient) -> None:
    _, csrf = await _signup(client, "quota@example.com")
    # Demo shop does NOT count toward the 1 external project limit.
    first = await client.post(
        "/api/projects",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "First External",
            "webhook_url": "https://one.example.com/hook",
            "check_url": "https://one.example.com/check",
            "check_token": "chk_tok_1234",
            "webhook_secret": "whsec_test_12345678",
        },
    )
    assert first.status_code == 201

    second = await client.post(
        "/api/projects",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "Second External",
            "webhook_url": "https://two.example.com/hook",
            "check_url": "https://two.example.com/check",
            "check_token": "chk_tok_5678",
            "webhook_secret": "whsec_test_87654321",
        },
    )
    assert second.status_code == 403
    assert second.json()["error"]["code"] == "project_quota_exceeded"


async def test_billing_webhook_passes_chaos_scenarios(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    billing_secret = "whsec_billing_test_secret_123"
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", billing_secret)
    get_settings.cache_clear()

    user_id, _csrf = await _signup(client, "bill@example.com")
    now_ts = int(time.time())

    # 1. Wrong signature rejected
    evt_bad = {"id": "evt_bad", "type": "checkout.session.completed", "created": now_ts, "data": {}}
    raw_bad = json.dumps(evt_bad).encode()
    resp_bad = await client.post(
        "/api/billing/webhook",
        content=raw_bad,
        headers={"Stripe-Signature": f"t={now_ts},v1={'0' * 64}"},
    )
    assert resp_bad.status_code == 400

    # 2. Stale timestamp rejected
    stale_hdr, _ = sign_stripe_payload(raw_bad, billing_secret, timestamp=now_ts - 900)
    resp_stale = await client.post(
        "/api/billing/webhook", content=raw_bad, headers={"Stripe-Signature": stale_hdr}
    )
    assert resp_stale.status_code == 400

    # 3. Duplicate checkout.session.completed (5 sequential + 5 parallel) -> Pro, 1 event row
    upgrade_evt = {
        "id": "evt_upgrade_once",
        "type": "checkout.session.completed",
        "created": now_ts,
        "data": {
            "object": {
                "client_reference_id": user_id,
                "customer": "cus_test_123",
                "subscription": "sub_test_123",
            }
        },
    }
    raw_up = json.dumps(upgrade_evt).encode()
    up_hdr, _ = sign_stripe_payload(raw_up, billing_secret, timestamp=now_ts)
    for _ in range(5):
        r = await client.post(
            "/api/billing/webhook", content=raw_up, headers={"Stripe-Signature": up_hdr}
        )
        assert r.status_code == 200
    parallel = await asyncio.gather(
        *[
            client.post(
                "/api/billing/webhook", content=raw_up, headers={"Stripe-Signature": up_hdr}
            )
            for _ in range(5)
        ]
    )
    assert all(r.status_code == 200 for r in parallel)

    factory = get_session_factory()
    async with factory() as session:
        user = await session.get(User, user_id)
        assert user is not None and user.plan == "pro"
        ev_count = await session.scalar(
            select(func.count(BillingProcessedEvent.id)).where(
                BillingProcessedEvent.event_id == "evt_upgrade_once"
            )
        )
        assert ev_count == 1

    # 4. Out-of-order: newer deletion arrives before older active update -> stays free
    del_evt = {
        "id": "evt_sub_deleted",
        "type": "customer.subscription.deleted",
        "created": now_ts + 120,
        "data": {
            "object": {
                "id": "sub_test_123",
                "customer": "cus_test_123",
                "status": "canceled",
            }
        },
    }
    raw_del = json.dumps(del_evt).encode()
    del_hdr, _ = sign_stripe_payload(raw_del, billing_secret, timestamp=now_ts)
    assert (
        await client.post(
            "/api/billing/webhook", content=raw_del, headers={"Stripe-Signature": del_hdr}
        )
    ).status_code == 200

    stale_active_evt = {
        "id": "evt_sub_stale_active",
        "type": "customer.subscription.updated",
        "created": now_ts + 60,
        "data": {"object": {"id": "sub_test_123", "customer": "cus_test_123", "status": "active"}},
    }
    raw_sa = json.dumps(stale_active_evt).encode()
    sa_hdr, _ = sign_stripe_payload(raw_sa, billing_secret, timestamp=now_ts)
    sa_resp = await client.post(
        "/api/billing/webhook", content=raw_sa, headers={"Stripe-Signature": sa_hdr}
    )
    assert sa_resp.status_code == 200
    assert sa_resp.json().get("ignored") == "stale_event"

    async with factory() as session:
        user = await session.get(User, user_id)
        assert user is not None and user.plan == "free"


async def test_chat_fallback_secret_scrubbing_and_anon_limit(
    app_instance, monkeypatch: pytest.MonkeyPatch
) -> None:
    await chat_rate_limiter.reset()
    monkeypatch.setenv("CHAT_RATE_LIMIT_ANON_PER_HOUR", "2")
    get_settings.cache_clear()

    transport = ASGITransport(app=app_instance)
    async with (
        AsyncClient(transport=transport, base_url="http://testserver") as user_client,
        AsyncClient(transport=transport, base_url="http://testserver") as anon_client,
    ):
        user_id, csrf = await _signup(user_client, "chat@example.com")

        # Unconfigured LLM gives clean SSE error fallback; secrets redacted in stored history
        secret_msg = "Help debug whsec_never_store_this_secret please"
        r = await user_client.post(
            "/api/chat/stream",
            headers={"X-CSRF-Token": csrf},
            json={"message": secret_msg},
        )
        assert r.status_code == 200
        assert "event: error" in r.text
        assert "LLM_API_KEY" in r.text

        # Missing CSRF on authenticated chat history clear is rejected
        bad_clear = await user_client.delete("/api/chat/history")
        assert bad_clear.status_code == 403

        factory = get_session_factory()
        async with factory() as session:
            stored = await session.scalar(
                select(ChatMessage).where(ChatMessage.user_id == user_id)
            )
            assert stored is not None
            assert "whsec_never_store_this_secret" not in stored.content
            assert "[REDACTED]" in stored.content

        # Too-long message rejected
        long_resp = await anon_client.post("/api/chat/stream", json={"message": "a" * 2000})
        assert long_resp.status_code == 400
        assert long_resp.json()["error"]["code"] == "message_too_long"

        # Anonymous rate limit enforced
        r1 = await anon_client.post("/api/chat/stream", json={"message": "hi"})
        r2 = await anon_client.post("/api/chat/stream", json={"message": "hi"})
        assert r1.status_code == 200
        assert r2.status_code == 200
        limited = await anon_client.post("/api/chat/stream", json={"message": "hi"})
        assert limited.status_code == 429
