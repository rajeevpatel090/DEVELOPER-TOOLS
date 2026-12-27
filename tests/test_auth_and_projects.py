"""Tests for M2 authentication, CSRF, rate limiting, tenant isolation, and projects."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from backend.db.models import Project, User
from backend.db.session import get_session_factory
from backend.security import decrypt_secret
from backend.security_ssrf import SafeHttpResponse


async def _signup(client: AsyncClient, email: str, password: str, name: str) -> str:
    resp = await client.post(
        "/api/auth/signup",
        json={"name": name, "email": email, "password": password},
    )
    assert resp.status_code == 201, resp.text
    set_cookie_headers = resp.headers.get_list("set-cookie")
    session_cookie = next(h for h in set_cookie_headers if h.startswith("pp_session="))
    assert "HttpOnly" in session_cookie
    assert "SameSite=lax" in session_cookie or "SameSite=Lax" in session_cookie
    return str(resp.json()["csrf_token"])


async def test_auth_signup_login_csrf_logout_and_google_hidden(client: AsyncClient) -> None:
    # Google OAuth hidden when env vars absent
    assert (await client.get("/api/auth/providers")).json()["google_auth_enabled"] is False
    assert (await client.get("/api/auth/google/login")).status_code == 404

    csrf = await _signup(client, "alice@example.com", "strongpass123", "Alice")

    # Password stored as Argon2id hash, never plaintext
    factory = get_session_factory()
    async with factory() as session:
        user = await session.scalar(select(User).where(User.email == "alice@example.com"))
        assert user is not None
        assert user.password_hash is not None
        assert user.password_hash.startswith("$argon2")
        assert "strongpass123" not in user.password_hash

    # Missing CSRF rejected
    no_csrf = await client.post(
        "/api/projects",
        json={
            "name": "No CSRF",
            "webhook_url": "https://example.com/hook",
            "check_url": "https://example.com/check",
            "check_token": "tok_test_1234",
            "webhook_secret": "whsec_test_12345678",
        },
    )
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"]["code"] == "csrf_invalid"

    # Logout invalidates session
    logout = await client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
    assert logout.status_code == 200
    assert (await client.get("/api/auth/me")).status_code == 401


async def test_login_rate_limit(client: AsyncClient) -> None:
    await _signup(client, "bob@example.com", "correcthorsebattery", "Bob")
    # First 3 bad attempts return 401, 4th returns 429
    for _ in range(3):
        resp = await client.post(
            "/api/auth/login",
            json={"email": "bob@example.com", "password": "wrongpassword"},
        )
        assert resp.status_code == 401
    limited = await client.post(
        "/api/auth/login",
        json={"email": "bob@example.com", "password": "wrongpassword"},
    )
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limited"
    assert limited.headers.get("retry-after")


async def test_two_users_cannot_see_each_others_projects(app_instance) -> None:
    transport = ASGITransport(app=app_instance)
    async with (
        AsyncClient(transport=transport, base_url="http://testserver") as client_a,
        AsyncClient(transport=transport, base_url="http://testserver") as client_b,
    ):
        csrf_a = await _signup(client_a, "usera@example.com", "password1234", "User A")
        csrf_b = await _signup(client_b, "userb@example.com", "password1234", "User B")

        raw_secret = "whsec_test_super_private_9988"
        raw_token = "chk_tok_secret_4455"
        create_resp = await client_a.post(
            "/api/projects",
            headers={"X-CSRF-Token": csrf_a},
            json={
                "name": "Alice Shop",
                "webhook_url": "https://alice.example.com/webhooks/stripe",
                "check_url": "https://alice.example.com/api/check",
                "check_token": raw_token,
                "webhook_secret": raw_secret,
            },
        )
        assert create_resp.status_code == 201, create_resp.text
        proj = create_resp.json()
        # Secrets never returned in full to browser
        assert raw_secret not in create_resp.text
        assert raw_token not in create_resp.text
        assert proj["webhook_secret_preview"] == "whsec_••••9988"
        assert proj["check_token_preview"] == "••••4455"

        # Encrypted at rest in DB
        factory = get_session_factory()
        async with factory() as session:
            row = await session.get(Project, proj["id"])
            assert row is not None
            assert raw_secret not in row.webhook_secret_encrypted
            assert raw_token not in row.check_token_encrypted
            assert decrypt_secret(row.webhook_secret_encrypted) == raw_secret
            assert decrypt_secret(row.check_token_encrypted) == raw_token

        # User B sees only their own auto-provisioned Demo shop project, never Alice's
        list_b = await client_b.get("/api/projects")
        assert list_b.status_code == 200
        items_b = list_b.json()["items"]
        assert all(item["id"] != proj["id"] for item in items_b)
        assert all(item["is_demo"] is True for item in items_b)

        pid = proj["id"]
        assert (await client_b.get(f"/api/projects/{pid}")).status_code == 404
        assert (
            await client_b.patch(
                f"/api/projects/{pid}",
                headers={"X-CSRF-Token": csrf_b},
                json={"name": "Hijack"},
            )
        ).status_code == 404
        assert (
            await client_b.delete(f"/api/projects/{pid}", headers={"X-CSRF-Token": csrf_b})
        ).status_code == 404
        assert (
            await client_b.post(
                f"/api/projects/{pid}/verify-domain", headers={"X-CSRF-Token": csrf_b}
            )
        ).status_code == 404
        assert (
            await client_b.post(
                f"/api/projects/{pid}/test-connection", headers={"X-CSRF-Token": csrf_b}
            )
        ).status_code == 404


@pytest.mark.parametrize(
    "field,value",
    [
        ("webhook_secret", "sk_" + "live_fake_key_should_fail"),
        ("webhook_secret", "rk_" + "live_fake_key_should_fail"),
        ("check_token", "sk_" + "live_in_token"),
        ("check_token", "rk_" + "live_in_token"),
    ],
)
async def test_live_stripe_keys_are_rejected(client: AsyncClient, field: str, value: str) -> None:
    csrf = await _signup(client, "keys@example.com", "password1234", "Key Checker")
    payload = {
        "name": "Key test",
        "webhook_url": "https://shop.example.com/webhooks/stripe",
        "check_url": "https://shop.example.com/api/check",
        "check_token": "chk_test_token_123",
        "webhook_secret": "whsec_test_secret_123456",
    }
    payload[field] = value
    resp = await client.post("/api/projects", headers={"X-CSRF-Token": csrf}, json=payload)
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "live_key_rejected"


async def test_ssrf_blocks_http_private_and_metadata_urls(client: AsyncClient) -> None:
    csrf = await _signup(client, "ssrf@example.com", "password1234", "SSRF Guard")
    bad_urls = [
        "http://example.com/webhooks/stripe",
        "https://169.254.169.254/latest/meta-data",
        "https://127.0.0.1/webhooks/stripe",
        "https://10.0.0.5/webhooks/stripe",
    ]
    for bad in bad_urls:
        resp = await client.post(
            "/api/projects",
            headers={"X-CSRF-Token": csrf},
            json={
                "name": "Blocked target",
                "webhook_url": bad,
                "check_url": "https://example.com/api/check",
                "check_token": "chk_test_1234",
                "webhook_secret": "whsec_test_12345678",
            },
        )
        assert resp.status_code == 400, f"Expected 400 for {bad}, got {resp.status_code}"


async def test_domain_verification_and_connection_contract(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    csrf = await _signup(client, "verify@example.com", "password1234", "Verifier")
    created = (
        await client.post(
            "/api/projects",
            headers={"X-CSRF-Token": csrf},
            json={
                "name": "Verified Shop",
                "webhook_url": "https://shop.example.com/webhooks/stripe",
                "check_url": "https://shop.example.com/api/check",
                "check_token": "chk_tok_9876",
                "webhook_secret": "whsec_test_98765432",
            },
        )
    ).json()
    pid = created["id"]
    token = created["verification_token"]

    # Mock domain verify fetch with exact token
    mock_verify = AsyncMock(
        return_value=SafeHttpResponse(
            status_code=200,
            body=f"{token}\n".encode(),
            headers={"content-type": "text/plain"},
            resolved_ip="93.184.216.34",
        )
    )
    monkeypatch.setattr("backend.api.projects.safe_request", mock_verify)

    verify_resp = await client.post(
        f"/api/projects/{pid}/verify-domain", headers={"X-CSRF-Token": csrf}
    )
    assert verify_resp.status_code == 200
    assert verify_resp.json()["verified"] is True
    assert verify_resp.json()["project"]["is_domain_verified"] is True
    assert mock_verify.await_args.args[1] == "https://shop.example.com/.well-known/paychaos-verify.txt"

    # Mock check URL contract response
    mock_check = AsyncMock(
        return_value=SafeHttpResponse(
            status_code=200,
            body=json.dumps({"orders": 0, "status": "none"}).encode("utf-8"),
            headers={"content-type": "application/json"},
            resolved_ip="93.184.216.34",
        )
    )
    monkeypatch.setattr("backend.api.projects.safe_request", mock_check)

    conn_resp = await client.post(
        f"/api/projects/{pid}/test-connection", headers={"X-CSRF-Token": csrf}
    )
    assert conn_resp.status_code == 200
    body = conn_resp.json()
    assert body["reachable"] is True
    assert body["contract_valid"] is True
    assert body["sample_response"] == {"orders": 0, "status": "none"}
    assert mock_check.await_args.kwargs["headers"]["X-PayChaos-Token"] == "chk_tok_9876"
