"""Tests for M4: dashboard, SSE stream, run comparison, and read-only share links."""

from __future__ import annotations

import asyncio

from httpx import ASGITransport, AsyncClient


async def _signup(client: AsyncClient, email: str) -> str:
    resp = await client.post(
        "/api/auth/signup",
        json={"name": "M4 Tester", "email": email, "password": "strongpassword123"},
    )
    assert resp.status_code == 201
    return str(resp.json()["csrf_token"])


async def _wait_for_run(client: AsyncClient, run_id: str) -> dict:
    for _ in range(150):
        data = (await client.get(f"/api/runs/{run_id}")).json()
        if data["status"] != "running":
            return data
        await asyncio.sleep(0.05)
    raise AssertionError("Run did not complete in time.")


async def test_dashboard_compare_sse_and_share(app_instance) -> None:
    transport = ASGITransport(app=app_instance)
    async with (
        AsyncClient(transport=transport, base_url="http://testserver") as client,
        AsyncClient(transport=transport, base_url="http://testserver") as anon,
    ):
        csrf = await _signup(client, "m4@example.com")

        dash_empty = (await client.get("/api/runs/dashboard")).json()
        assert dash_empty["total_runs"] == 0
        demo_id = dash_empty["demo_project_id"]

        # Buggy run
        buggy_id = (
            await client.post(
                "/api/runs",
                headers={"X-CSRF-Token": csrf},
                json={"project_id": demo_id},
            )
        ).json()["id"]
        buggy = await _wait_for_run(client, buggy_id)
        assert buggy["score"] == 0

        # SSE stream endpoint returns complete snapshot
        sse_resp = await client.get(f"/api/runs/{buggy_id}/stream")
        assert sse_resp.status_code == 200
        assert "text/event-stream" in sse_resp.headers.get("content-type", "")
        assert "event: complete" in sse_resp.text

        # Switch to fixed & run
        await client.patch(
            "/api/demo-shop/mode",
            headers={"X-CSRF-Token": csrf},
            json={"mode": "fixed"},
        )
        fixed_id = (
            await client.post(
                "/api/runs",
                headers={"X-CSRF-Token": csrf},
                json={"project_id": demo_id},
            )
        ).json()["id"]
        fixed = await _wait_for_run(client, fixed_id)
        assert fixed["score"] == 100

        # Compare buggy -> fixed (+100 pts)
        comp = (await client.get(f"/api/runs/compare?base={buggy_id}&target={fixed_id}")).json()
        assert comp["score_delta"] == 100
        assert len(comp["scenarios"]) == 5

        # Dashboard score trend populated
        dash_after = (await client.get("/api/runs/dashboard")).json()
        assert dash_after["total_runs"] == 2
        assert len(dash_after["score_trend"]) == 2

        # Share link enable -> anon can read sanitized report (no secrets/signatures)
        share_on = (
            await client.post(
                f"/api/runs/{fixed_id}/share",
                headers={"X-CSRF-Token": csrf},
                json={"enabled": True},
            )
        ).json()
        assert share_on["share_enabled"] is True
        token = share_on["share_token"]
        public_resp = await anon.get(f"/api/share/{token}")
        assert public_resp.status_code == 200
        public_data = public_resp.json()
        assert public_data["score"] == 100
        for d in public_data["deliveries"]:
            hdrs = {k.lower(): v for k, v in d["request_headers"].items()}
            if "stripe-signature" in hdrs:
                assert hdrs["stripe-signature"] == "[REDACTED]"

        # Share link disable -> anon gets 404
        share_off = (
            await client.post(
                f"/api/runs/{fixed_id}/share",
                headers={"X-CSRF-Token": csrf},
                json={"enabled": False},
            )
        ).json()
        assert share_off["share_enabled"] is False
        assert (await anon.get(f"/api/share/{token}")).status_code == 404
