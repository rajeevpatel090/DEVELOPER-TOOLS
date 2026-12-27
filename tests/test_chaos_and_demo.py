"""Tests for M3: Stripe signing, demo shop buggy vs fixed, 5 scenarios, SSRF, and recovery."""

from __future__ import annotations

import asyncio
import socket
import time

import pytest
from httpx import ASGITransport, AsyncClient

from sqlalchemy import select

from backend.chaos.runner import mark_interrupted_runs_on_startup
from backend.chaos.stripe_events import (
    build_payment_intent_succeeded,
    serialize_event,
    sign_stripe_payload,
    verify_stripe_signature,
)
from backend.db.models import ChaosRun, Project
from backend.db.session import get_session_factory
from backend.errors import AppError
from backend.security_ssrf import resolve_checked_ip, validate_url_syntax


async def _signup(client: AsyncClient, email: str, name: str = "Tester") -> str:
    resp = await client.post(
        "/api/auth/signup",
        json={"name": name, "email": email, "password": "strongpassword123"},
    )
    assert resp.status_code == 201, resp.text
    return str(resp.json()["csrf_token"])


async def _wait_for_run(client: AsyncClient, run_id: str, timeout_s: float = 15.0) -> dict:
    deadline = asyncio.get_running_loop().time() + timeout_s
    while asyncio.get_running_loop().time() < deadline:
        resp = await client.get(f"/api/runs/{run_id}")
        assert resp.status_code == 200
        data = resp.json()
        if data["status"] != "running":
            return data
        await asyncio.sleep(0.05)
    raise AssertionError(f"Run {run_id} did not finish in time.")


def test_stripe_signature_build_and_verify() -> None:
    secret = "whsec_unit_test_secret"
    evt = build_payment_intent_succeeded(amount_cents=4900)
    raw = serialize_event(evt)
    now_ts = int(time.time())
    header, ts = sign_stripe_payload(raw, secret, timestamp=now_ts)
    assert header.startswith(f"t={now_ts},v1=")
    assert ts == now_ts

    ok, _ = verify_stripe_signature(raw, header, secret, now_timestamp=now_ts)
    assert ok is True

    # Tampered body fails
    bad_ok, _ = verify_stripe_signature(raw + b" ", header, secret, now_timestamp=now_ts)
    assert bad_ok is False

    # Stale timestamp fails
    old_hdr, _ = sign_stripe_payload(raw, secret, timestamp=now_ts - 900)
    old_ok, _ = verify_stripe_signature(raw, old_hdr, secret, now_timestamp=now_ts)
    assert old_ok is False


async def test_new_user_gets_demo_project_automatically(client: AsyncClient) -> None:
    await _signup(client, "newdemo@example.com")
    projects = (await client.get("/api/projects")).json()["items"]
    assert len(projects) == 1
    assert projects[0]["is_demo"] is True
    assert projects[0]["is_domain_verified"] is True
    assert projects[0]["webhook_url"] == "/demo-shop/webhook"
    assert projects[0]["check_url"] == "/demo-shop/check"


async def test_demo_shop_buggy_fails_and_fixed_passes_all_five(client: AsyncClient) -> None:
    csrf = await _signup(client, "chaos@example.com")
    shop = (await client.get("/api/demo-shop")).json()
    demo_project_id = shop["project_id"]
    assert shop["mode"] == "buggy"

    # 1. Buggy mode fails all 5 scenarios (score 0)
    buggy_start = await client.post(
        "/api/runs",
        headers={"X-CSRF-Token": csrf},
        json={"project_id": demo_project_id},
    )
    assert buggy_start.status_code == 202
    buggy_detail = await _wait_for_run(client, buggy_start.json()["id"])
    assert buggy_detail["status"] == "completed"
    assert buggy_detail["score"] == 0
    assert buggy_detail["passed_count"] == 0
    assert buggy_detail["total_count"] == 5
    # Verify deliveries persisted (5 + 2 + 10 + 2 + 2 = 21 deliveries)
    assert len(buggy_detail["deliveries"]) == 21
    by_key_buggy = {f["scenario_key"]: f for f in buggy_detail["findings"]}
    assert by_key_buggy["duplicate_5"]["orders_observed"] == 5
    assert by_key_buggy["out_of_order_refund"]["status_observed"] == "paid"
    assert by_key_buggy["parallel_10"]["orders_observed"] == 10
    assert by_key_buggy["delayed_retry"]["orders_observed"] == 2
    assert by_key_buggy["bad_signature_old_ts"]["orders_observed"] >= 1

    # 2. Switch to fixed mode -> passes all 5 scenarios (score 100)
    mode_resp = await client.patch(
        "/api/demo-shop/mode",
        headers={"X-CSRF-Token": csrf},
        json={"mode": "fixed"},
    )
    assert mode_resp.status_code == 200
    assert mode_resp.json()["mode"] == "fixed"

    fixed_start = await client.post(
        "/api/runs",
        headers={"X-CSRF-Token": csrf},
        json={"project_id": demo_project_id},
    )
    assert fixed_start.status_code == 202
    fixed_detail = await _wait_for_run(client, fixed_start.json()["id"])
    assert fixed_detail["status"] == "completed"
    assert fixed_detail["score"] == 100
    assert fixed_detail["passed_count"] == 5
    by_key_fixed = {f["scenario_key"]: f for f in fixed_detail["findings"]}
    assert by_key_fixed["duplicate_5"]["orders_observed"] == 1
    assert by_key_fixed["out_of_order_refund"]["status_observed"] == "refunded"
    assert by_key_fixed["parallel_10"]["orders_observed"] == 1
    assert by_key_fixed["delayed_retry"]["orders_observed"] == 1
    assert by_key_fixed["bad_signature_old_ts"]["orders_observed"] == 0
    assert by_key_fixed["bad_signature_old_ts"]["evidence"]["statuses"] == [400, 400]


async def test_unverified_external_project_cannot_start_run(client: AsyncClient) -> None:
    csrf = await _signup(client, "unverified@example.com")
    proj = (
        await client.post(
            "/api/projects",
            headers={"X-CSRF-Token": csrf},
            json={
                "name": "Unverified External",
                "webhook_url": "https://shop.example.com/hook",
                "check_url": "https://shop.example.com/check",
                "check_token": "chk_tok_1234",
                "webhook_secret": "whsec_test_12345678",
            },
        )
    ).json()
    resp = await client.post(
        "/api/runs",
        headers={"X-CSRF-Token": csrf},
        json={"project_id": proj["id"]},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "domain_not_verified"


async def test_runs_are_isolated_between_users(app_instance) -> None:
    transport = ASGITransport(app=app_instance)
    async with (
        AsyncClient(transport=transport, base_url="http://testserver") as client_a,
        AsyncClient(transport=transport, base_url="http://testserver") as client_b,
    ):
        csrf_a = await _signup(client_a, "ra@example.com")
        await _signup(client_b, "rb@example.com")

        shop_a = (await client_a.get("/api/demo-shop")).json()
        run_id = (
            await client_a.post(
                "/api/runs",
                headers={"X-CSRF-Token": csrf_a},
                json={"project_id": shop_a["project_id"], "scenario_keys": ["duplicate_5"]},
            )
        ).json()["id"]
        await _wait_for_run(client_a, run_id)

        assert (await client_b.get("/api/runs")).json()["total"] == 0
        assert (await client_b.get(f"/api/runs/{run_id}")).status_code == 404


async def test_startup_recovery_marks_running_runs_interrupted(client: AsyncClient) -> None:
    await _signup(client, "recover@example.com")
    factory = get_session_factory()
    async with factory() as session:
        proj = (await session.scalars(select(Project).limit(1))).first()
        assert proj is not None
        run = ChaosRun(
            user_id=proj.user_id,
            project_id=proj.id,
            status="running",
            selected_scenarios=["duplicate_5"],
            total_count=1,
        )
        session.add(run)
        await session.commit()
        run_id = run.id

    count = await mark_interrupted_runs_on_startup()
    assert count == 1
    detail = (await client.get(f"/api/runs/{run_id}")).json()
    assert detail["status"] == "interrupted"
    assert detail["finished_at"] is not None


async def test_ssrf_strict_rules_and_dns_pinning(monkeypatch: pytest.MonkeyPatch) -> None:
    disallowed = [
        "http://example.com/hook",
        "https://user:pass@example.com/hook",
        "https://127.0.0.1/hook",
        "https://10.2.3.4/hook",
        "https://172.16.0.1/hook",
        "https://192.168.1.1/hook",
        "https://169.254.169.254/latest/meta-data",
        "https://metadata.google.internal/",
    ]
    for url in disallowed:
        with pytest.raises(AppError):
            validate_url_syntax(url, allow_local=False)

    # Localhost allowed ONLY when allow_local=True
    validate_url_syntax("http://localhost:9000/hook", allow_local=True)
    with pytest.raises(AppError):
        validate_url_syntax("http://localhost:9000/hook", allow_local=False)

    # DNS resolving to private IP is blocked
    def fake_getaddrinfo(_host, _port, **_kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.42", 443))]

    monkeypatch.setattr("backend.security_ssrf.socket.getaddrinfo", fake_getaddrinfo)
    with pytest.raises(AppError) as exc_info:
        await resolve_checked_ip("evil-rebind.example.com", 443, allow_local=False)
    assert exc_info.value.code == "ssrf_blocked"

    # DNS resolving to public IP returns pinned IP
    def fake_public_dns(_host, _port, **_kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]

    monkeypatch.setattr("backend.security_ssrf.socket.getaddrinfo", fake_public_dns)
    ip = await resolve_checked_ip("shop.example.com", 443, allow_local=False)
    assert ip == "93.184.216.34"
