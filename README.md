# PayParakh

Find where your payments break before your customers do. PayParakh tests how an app handles bad Stripe webhook delivery (duplicated, reordered, parallel, delayed, badly signed), checks the resulting state, gives a resilience score, and suggests fixes.

See [PROJECT.md](PROJECT.md) for the full specification and milestone plan.

## Completed milestones

### Milestone 1 — Foundation, design system, landing page
- Folder structure: `backend/`, `frontend/`, `tests/`, `alembic/`, and one-command local runner `run_local.py`.
- FastAPI app with `/api/health`, environment-driven settings (`DATABASE_URL` → `postgresql+asyncpg://` with SSL preserved and pool capped at `<= 3`), structured JSON logging with secret redaction, single JSON error format (`{"error": {"code", "message", "details"}}`), gzip, immutable hashed asset caching, and SPA fallback serving `backend/static/`.
- 10 reusable Vue 3 + TypeScript (strict) design system components under `frontend/src/components/ui/`: `UiButton`, `UiInput`, `UiSelect`, `UiCard`, `UiTable`, `UiBadge`, `UiModal`, `UiToast`, `UiSkeleton`, `UiEmptyState` (preview at `/design-system`).
- Landing page with headline *"Find where your payments break before your customers do"*, interactive HTML/CSS demo timeline (1 payment → 5 orders, **Apply fix** toggle → 1 order), How it works, 5 failure scenarios, Free & Pro pricing, FAQ, and light footer.

### Milestone 2 — Auth and projects
- Signup, login, logout with **Argon2id** password hashing (`argon2-cffi`), DB-backed server sessions (`sessions` table storing SHA-256 token hashes), `HttpOnly`, `Secure` (on HTTPS/production), `SameSite=Lax` cookies, session-bound `X-CSRF-Token` + `Origin` protection, and sliding-window login rate limiting (`429` with `Retry-After`).
- Optional Google OAuth (`/api/auth/google/login` & `/callback`) — hidden in the UI and returns `404` unless `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` are set.
- Route guards and authenticated app shell (`AppShell.vue` with desktop sidebar and mobile drawer down to 360px).
- Projects CRUD (`/api/projects`) with strict per-user isolation, paginated lists + search, **Fernet encryption at rest** for `check_token` and `webhook_secret` (only masked previews returned to the browser), and live Stripe key rejection (`sk_live_`, `rk_live_`).
- Domain ownership check: verifies exact token at `https://{domain}/.well-known/paychaos-verify.txt` via SSRF-safe DNS-pinned client (HTTPS only, blocks private/loopback/link-local/metadata IPs, no redirects, 10s timeout, response cap).
- 3-step New Project Wizard (`/app/projects/new`) with live **Test connection** check for the contract: `GET {check_url}?payment_intent={id}` with header `X-PayChaos-Token` → `{"orders": number, "status": "paid|refunded|none"}`.

### Milestone 3 — Chaos engine and demo shop
- Built-in Demo Shop inside the same app at `/demo-shop/webhook` and `/demo-shop/check` with `buggy` and `fixed` modes (`fixed` verifies raw-body HMAC-SHA256 `Stripe-Signature` + 300s tolerance, inserts `event_id` into `demo_processed_events` with a DB `UNIQUE` constraint, and handles out-of-order refunds).
- Every new user automatically gets a ready, pre-verified **Demo shop** project on signup (and Google OAuth signup).
- Stripe-format event builder for `payment_intent.succeeded` and `charge.refunded` signed with `Stripe-Signature: t=<unix>,v1=<hex>`.
- All 5 scenarios with deterministic pass rules:
  1. Same event 5 times → exactly 1 order
  2. Refund arrives before success → final status `refunded`
  3. 10 parallel deliveries → exactly 1 order
  4. First delivery delayed, then retried → exactly 1 order
  5. Wrong signature and old timestamp → `4xx` response, `0` orders
- Async runner saves every delivery (`deliveries` table) and finding (`findings` table), computes `score = round(passed / total * 100)`, blocks unverified external domains, marks `running` runs as `interrupted` on restart, and enforces strict SSRF protection (`safe_request`: HTTPS public hosts only, DNS IP pinning, no redirects, 10s timeout, response size cap).
- Interactive `/app/demo-shop` page to switch between `buggy` and `fixed` mode and run all 5 scenarios live.

## One-command local run

```bash
python run_local.py
```

Pass `--build` to rebuild the frontend first:

```bash
python run_local.py --build
```

Open `http://127.0.0.1:8000` (landing page), `/login`, `/signup`, `/app`, `/design-system`, and `/api/health`.

### Optional local PostgreSQL

```bash
docker compose up -d
```

Copy `.env.example` to `.env` and uncomment `DATABASE_URL`. Without `DATABASE_URL`, local dev uses SQLite under `DATA_DIR/payparakh.db`.

## Tests, lint, and migrations

```bash
npm --prefix frontend run build
python -m pytest -q
ruff check backend tests main.py run_local.py alembic
alembic upgrade head
```

## Deploy to Embarko

- No Dockerfile. `embarko.json` declares `"database": "postgres"`.
- `main.py` reads `PORT` and binds `0.0.0.0:$PORT`.
- Set `SECRET_ENCRYPTION_KEY` in Embarko env vars for production secret encryption.
- Persistent files go under `DATA_DIR`.
- Rebuild `backend/static/` (`npm --prefix frontend run build`) before deploying.
