# PayParakh — Project specification

## Product

PayParakh tests how an app handles bad Stripe webhook delivery before real customers do. It sends signed test events (duplicated, reordered, parallel, delayed, badly signed), checks the app's resulting state, gives a resilience score, and suggests fixes.

> **Contract note:** The external domain verification path (`/.well-known/paychaos-verify.txt`) and check-endpoint token header (`X-PayChaos-Token`) follow the exact contract defined in the milestone specifications so existing integrations and tests match byte-for-byte.

## Stack

- **Backend:** Python 3.12+, FastAPI, async SQLAlchemy 2, `asyncpg`, Alembic, Pydantic v2, `httpx`.
- **Frontend:** Vue 3, TypeScript (strict), Vite, Tailwind CSS, Pinia, Vue Router (lazy-loaded routes).
- **Database:** PostgreSQL in production (`DATABASE_URL`, converted to `postgresql+asyncpg://` with SSL preserved and pool capped at `<= 3` connections). Local dev may use Docker Postgres or SQLite under `DATA_DIR`.
- **Single process:** FastAPI serves `/api` and the built Vue app (`backend/static/`). No Celery, no Redis, no separate worker. Runs use `asyncio` tasks with state persisted in the database.
- **Hosting:** `embarko.ai`. No Dockerfile. Listen on `PORT`. Store persistent files under `DATA_DIR`. Root `embarko.json` specifies `"database": "postgres"`.

## Performance rules

- All I/O is async. Never block the event loop.
- Every outbound request has a timeout. LLM calls are cancellable.
- Paginate all lists. Add indexes for every foreign key and list query.
- Lazy-load routes. Gzip responses. Long immutable cache headers for hashed assets.
- Run tasks that were `running` at restart are marked `interrupted`.

## UI rules (light theme only)

- Background `#FAFAF9`, surface `#FFFFFF`, text `#18181B`, muted `#62626B`, border `#E4E4E7`, accent cobalt `#2F54EB`.
- Red `#D92D20` and green `#12A150` **only** for fail and pass. No teal, no forest green.
- IBM Plex Sans for UI. IBM Plex Mono only for code and payloads. Self-host fonts.
- Radius `6px`. Thin borders. Almost no shadows.
- No gradients, glassmorphism, emoji icons, fake testimonials, or fake numbers.
- No all-caps eyebrow labels. Sentence case everywhere. Left-aligned layouts.
- Use `lucide-vue-next` icons. Every screen has loading, empty, and error states.
- Works from `360px` width. Visible keyboard focus. Respect `prefers-reduced-motion`.

## Quality & security rules

- Type hints and TypeScript strict mode. Small files, clear folders (`backend/`, `frontend/`, `tests/`).
- Secrets only in env variables. Encrypt project webhook secrets at rest in DB; never return them in full to the browser; never log secrets.
- Reject live Stripe keys (`sk_live_`, `rk_live_`).
- Check URL contract: `GET {check_url}?payment_intent={id}` with header `X-PayChaos-Token` returns `{"orders": number, "status": "paid|refunded|none"}`.
- Domain ownership check: target domain serves verification token at `/.well-known/paychaos-verify.txt` before any run is allowed.
- Write tests with each feature. No placeholder or fake buttons.
- After each milestone: run tests and build, update README, show the result, and wait for user OK before committing and pushing.

## Milestones

1. **M1 — Foundation, design system, landing page, first deploy** (`M1: foundation, design system, landing page`)
2. **M2 — Auth and projects** (`M2: auth and projects`)
3. **M3 — Chaos engine and demo shop** (`M3: chaos engine and demo shop`)
4. **M4 — Live run screen, reports, dashboard** (`M4: live runs, reports, dashboard`)
5. **M5 — Stripe billing and AI chat assistant** (`M5: billing and AI assistant`)
6. **M6 — Hardening, speed, polish, submission** (`M6: hardening and release`)
