# PayParakh

Find where your payments break before your customers do. PayParakh tests how an app handles bad Stripe webhook delivery (duplicated, reordered, parallel, delayed, badly signed), checks the resulting state, gives a resilience score, and suggests fixes.

See [PROJECT.md](PROJECT.md) for the full specification and milestone plan.

## Milestone 1 status

- Folder structure: `backend/`, `frontend/`, `tests/`, plus `alembic/` and one-command local runner `run_local.py`.
- FastAPI app with `/api/health`, environment-driven settings (`DATABASE_URL` normalized to `postgresql+asyncpg://` with SSL preserved and pool capped at `<= 3`), structured JSON logging with secret redaction, single error format (`{"error": {"code", "message", "details"}}`), gzip, immutable hashed asset caching, and Alembic baseline migration.
- Vue 3 + TypeScript (strict) + Tailwind CSS design system with 10 reusable components under `frontend/src/components/ui/`: `UiButton`, `UiInput`, `UiSelect`, `UiCard`, `UiTable`, `UiBadge`, `UiModal`, `UiToast`, `UiSkeleton`, `UiEmptyState`.
- Landing page featuring:
  - Headline: *"Find where your payments break before your customers do"*
  - Interactive HTML/CSS demo event timeline (1 payment creates 5 orders, with an **Apply fix** toggle showing 1 order)
  - 3-step How it works, the 5 failure scenarios with pass rules, Free & Pro pricing, FAQ, and light footer
- Self-hosted Latin subsets of **IBM Plex Sans** and **IBM Plex Mono**.
- Production frontend build output served from `backend/static/` by FastAPI (page refresh works on any route).

## One-command local run

```bash
python run_local.py
```

Pass `--build` to force a frontend rebuild before starting:

```bash
python run_local.py --build
```

Open `http://127.0.0.1:8000` (landing page), `http://127.0.0.1:8000/design-system` (UI component kit), and `http://127.0.0.1:8000/api/health`.

### Optional local PostgreSQL

```bash
docker compose up -d
```

Copy `.env.example` to `.env` and uncomment `DATABASE_URL`. Without `DATABASE_URL`, local dev uses SQLite under `DATA_DIR/payparakh.db`.

## Tests, lint, and migrations

```bash
npm --prefix frontend run build
pytest -q
ruff check backend tests main.py run_local.py alembic
alembic upgrade head
```

## Deploy to Embarko

- No Dockerfile. `embarko.json` declares `"database": "postgres"`.
- `main.py` reads `PORT` and binds `0.0.0.0:$PORT`.
- Persistent files go under `DATA_DIR`.
- Rebuild `backend/static/` (`npm --prefix frontend run build`) before uploading/deploying.
