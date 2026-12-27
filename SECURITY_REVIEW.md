# PayParakh — Security Review (Milestone 6)

## Findings & fixes applied in M6

1. **CSRF on optional-auth chat routes (Fixed)**
   - *Finding:* `POST /api/chat/stream` and `DELETE /api/chat/history` accept both signed-in and anonymous callers; previously, a signed-in user lacked an explicit `X-CSRF-Token` check on those endpoints.
   - *Fix:* Enforced constant-time `X-CSRF-Token` validation against the DB session whenever `auth is not None` in `backend/api/chat.py`, and added regression assertion in `tests/test_m5_billing_and_chat.py`.

2. **Browser hardening headers (Fixed)**
   - *Finding:* `Permissions-Policy` and `Strict-Transport-Security` (HTTPS/production) were not yet set.
   - *Fix:* Added `Permissions-Policy: camera=(), microphone=(), geolocation=()` on all responses and `Strict-Transport-Security: max-age=31536000; includeSubDomains` when served over HTTPS or `APP_ENV=production` in `backend/main.py`.

## Verified security controls

- **Authentication & passwords:** Argon2id (`argon2-cffi`), DB-backed server sessions storing SHA-256 hashes of random 32-byte tokens (`HttpOnly`, `SameSite=Lax`, `Secure` on HTTPS/production).
- **Rate limiting:** Sliding-window limits on `/api/auth/login` (per IP and per `(IP, email)`) returning `429` with `Retry-After`, and separate hourly limits on `/api/chat/stream` (higher for signed-in users, lower for anonymous visitors).
- **CSRF protection:** Session-bound `X-CSRF-Token` + `Origin` check on all state-changing authenticated endpoints.
- **Tenant isolation:** Every `projects`, `runs`, `findings`, `deliveries`, and `chat_messages` query filters strictly by `user_id == auth.user.id` (cross-user access returns `404`). Tested with two users.
- **Secrets management:** Project `webhook_secret` and `check_token` encrypted at rest via **Fernet** (`cryptography`). Only masked previews (`whsec_••••9988`, `••••4455`) are returned. Live Stripe keys (`sk_live_`, `rk_live_`) are rejected on input. Redaction filter strips secrets from structured JSON logs and LLM prompts/history.
- **SSRF protection:** External requests enforce HTTPS (HTTP/localhost only with `ALLOW_LOCAL_TARGETS=true`), resolve DNS asynchronously, reject private/loopback/link-local/reserved/metadata IPs, connect to the verified IP with SNI, disable redirects, enforce a 10s timeout, and cap response size.
- **Domain ownership:** External chaos runs are blocked (`400 domain_not_verified`) until `https://{domain}/.well-known/paychaos-verify.txt` serves the project's exact verification token.
- **Billing webhook safety:** Verifies `Stripe-Signature` HMAC-SHA256 + 300s timestamp tolerance, atomically deduplicates `event_id` via a DB `UNIQUE` constraint, and guards against out-of-order updates using `last_billing_event_created`.
- **AI prompt injection & XSS defense:** Webhook payloads/findings are wrapped inside `<untrusted_data>` tags with explicit system instructions, secrets are scrubbed, and the frontend markdown renderer HTML-escapes all output before rendering safe inline formatting and fenced code blocks.
- **Share links:** Random URL-safe tokens, toggleable on/off, all sensitive headers (including `Stripe-Signature` and `X-PayChaos-Token`) redacted.

## Verification notes

- `python -m pytest -q`: **30 passed, 0 failed** (including M6 CSRF regression check on `DELETE /api/chat/history`).
- `ruff check backend tests main.py run_local.py alembic`: **All checks passed**.
- Dependency audit: `npm --prefix frontend audit --omit=dev` could not reach `registry.npmjs.org` from this environment (`ENOTFOUND`); re-run in CI or on an online shell before submission.
- Playwright visual/e2e screenshots and live Embarko redeploy survival test require a live browser/Embarko environment and should be executed right after deploying to Embarko.
