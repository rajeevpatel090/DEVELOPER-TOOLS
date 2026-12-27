# PayParakh

**Find where your payments break before your customers do.**

PayParakh sends signed Stripe test webhook events (duplicated, out-of-order, parallel, delayed, badly signed, and stale), inspects the target app's resulting order state, scores resilience from 0 to 100, and suggests concrete fixes.

See [PROJECT.md](PROJECT.md) for the full specification, [SECURITY_REVIEW.md](SECURITY_REVIEW.md) for the M6 security audit, and [DEMO_SCRIPT.md](DEMO_SCRIPT.md) for the 2-minute demo walkthrough.

## Architecture

```mermaid
flowchart LR
  Browser["Vue 3 + TypeScript SPA\n(self-hosted IBM Plex)"]
  API["FastAPI Single Process\n(main.py on 0.0.0.0:$PORT)"]
  DB[("PostgreSQL (asyncpg, pool <= 3)\nor local SQLite under DATA_DIR")]
  Demo["Built-in Demo Shop\n(/demo-shop/webhook & /check)"]
  Ext["Verified External Target\n(HTTPS + DNS-pinned SSRF guard)"]
  Stripe["Stripe Test Billing API\n(Checkout, Portal, Webhook)"]
  LLM["Optional LLM Provider\n(streaming SSE, redacted)"]

  Browser <-->|REST + SSE + HttpOnly Cookie + CSRF| API
  API <--> DB
  API <-->|ASGITransport| Demo
  API -->|HMAC-SHA256 signed POST| Ext
  API <--> Stripe
  API -->|Optional stream| LLM
```

## Milestones completed

- **M1 — Foundation, design system, landing page:** `backend/`, `frontend/`, `tests/`, `run_local.py`, `/api/health`, structured JSON logs, single JSON error envelope, Alembic migrations, 10 reusable Vue UI primitives, and landing page with interactive **Apply fix** demo timeline.
- **M2 — Auth and projects:** Argon2id passwords, DB-backed sessions (`HttpOnly`, `SameSite=Lax`, `Secure` on HTTPS/prod), `X-CSRF-Token` + `Origin` checks, login rate limiting, optional Google OAuth (hidden when unset), desktop sidebar / mobile drawer app shell, Projects CRUD with Fernet-encrypted secrets, live key rejection (`sk_live_`, `rk_live_`), SSRF-safe DNS-pinned outbound client, domain verification (`/.well-known/paychaos-verify.txt`), and 3-step New Project Wizard with **Test connection**.
- **M3 — Chaos engine and demo shop:** Built-in `/demo-shop` (`buggy` vs `fixed` mode with DB `UNIQUE` event ID constraint), auto-provisioned Demo shop project per user, authentic Stripe `t=<unix>,v1=<hex>` signing, 5 failure scenarios with pass rules, async runner persisting every delivery and finding, and restart recovery (`running` → `interrupted`).
- **M4 — Live runs, reports, dashboard:** Run setup (`/app/runs/new`), live **SSE** run timeline with polling fallback (`/app/runs/:id`) where duplicate orders turn red immediately, payload/response inspector, rule-based suggested fix code with copy button, before/after run comparison (`/app/runs/compare`), toggleable read-only share links (`/share/:token`), and Dashboard with HTML/CSS score trend chart.
- **M5 — Stripe billing and AI assistant:** Free (1 project, 20 runs/mo) vs Pro (10 projects, 500 runs/mo) quotas (demo runs never count), Stripe test Checkout & Portal, idempotent + out-of-order-safe `/api/billing/webhook`, and global streaming AI assistant (`ChatDrawer.vue`) with Stop button, sanitised markdown + code copy button, per-user history, run context + **"Why did this fail?"**, prompt-injection delimiters, secret redaction, and hourly rate limits.
- **M6 — Hardening, speed, docs:** CSRF enforcement on authenticated chat endpoints, `Permissions-Policy` + HSTS headers, security audit, 20-user load test, architecture diagram, and 2-minute demo script.

## Performance snapshot (M6 load test)

Tested against a single `python main.py` process (20 concurrent users × 5 requests across `/api/health`, `/`, and `/api/runs/scenarios`):

- **Total requests:** 100
- **Errors:** 0 (0.0%)
- **Total duration:** 0.53 s
- **Throughput:** 190.3 req/s
- **Latency:** p50 `77.5 ms`, p95 `208.2 ms`, max `294.5 ms`

Frontend production bundle (`backend/static/`): `index.js` `50.31 kB` gzip, `index.css` `6.49 kB` gzip, all routes lazy-loaded, self-hosted Latin **IBM Plex Sans** & **IBM Plex Mono**.

## One-command local run

```bash
python run_local.py
```

Pass `--build` to rebuild the frontend before launching:

```bash
python run_local.py --build
```

Optional local PostgreSQL:

```bash
docker compose up -d
```

## Environment variables

| Variable | Required | Purpose |
| --- | --- | --- |
| `PORT` | No (`8000`) | Listening port (set by Embarko) |
| `DATA_DIR` | No (`./data`) | Persistent directory for SQLite dev DB / key fallback |
| `DATABASE_URL` | Prod | PostgreSQL URL (auto-converted to `postgresql+asyncpg://`, SSL preserved, pool `<= 3`) |
| `APP_ENV` | No (`development`) | Set to `production` on live deploy |
| `SECRET_ENCRYPTION_KEY` | Prod | Key for Fernet encryption of project secrets at rest |
| `COOKIE_SECURE` | No | Overrides cookie `Secure` flag (`true` automatically on HTTPS/prod) |
| `ALLOW_LOCAL_TARGETS` | No (`false`) | Set `true` only to test localhost webhook URLs in local dev |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | No | Enables Google login button when both are set |
| `STRIPE_SECRET_KEY` / `STRIPE_WEBHOOK_SECRET` / `STRIPE_PRO_PRICE_ID` | No | Enables Stripe test-mode billing checkout, portal, and webhook |
| `LLM_PROVIDER` / `LLM_API_KEY` / `LLM_MODEL` | No | Enables streaming AI webhook assistant |

## Tests, lint, and migrations

```bash
npm --prefix frontend run build
python -m pytest -q
ruff check backend tests main.py run_local.py alembic
alembic upgrade head
```
