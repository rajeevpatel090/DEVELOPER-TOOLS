"""Tests for /api/health, consistent error format, and SPA route refresh."""

from __future__ import annotations

from httpx import AsyncClient


async def test_health_endpoint_returns_ok(client: AsyncClient) -> None:
    resp = await client.get("/api/health")
    assert resp.status_code == 200
    assert resp.headers.get("x-request-id")
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("cache-control") == "no-store"

    data = resp.json()
    assert data["status"] == "ok"
    assert data["app"] == "PayParakh"
    assert data["database"] == "sqlite"
    assert data["google_auth_enabled"] is False
    assert data["ai_enabled"] is False


async def test_unknown_api_route_uses_standard_error_envelope(client: AsyncClient) -> None:
    resp = await client.get("/api/does-not-exist")
    assert resp.status_code == 404
    body = resp.json()
    assert "error" in body
    assert body["error"]["code"] == "not_found"
    assert isinstance(body["error"]["message"], str)


async def test_spa_route_refresh_serves_index_or_api_only(client: AsyncClient) -> None:
    resp = await client.get("/pricing")
    assert resp.status_code == 200
    # After frontend build, serves HTML; before build, serves api-only JSON.
    content_type = resp.headers.get("content-type", "")
    assert "text/html" in content_type or "application/json" in content_type
