# Design Decisions

## Architecture

- **Strict layering** (`router → service → repository → models`) enforced by `.importlinter` — keeps business logic framework-free and testable. Every module owns its concern: routers parse/marshal, services own rules, repositories own SQL, models own schema.
- **Status machine as pure data** — `state_machine.py` is a transition matrix with zero DB/FastAPI code, so every legal/illegal transition is exhaustively unit-tested.
- **Capacity via `FOR UPDATE` row lock + peak-concurrency sweep line** — prevents overbooking under concurrent requests; covered by concurrency tests.

## Authentication

- **Rotating refresh tokens** — HttpOnly/SameSite cookies, `X-Requested-With` + origin checks, token family revocation on reuse. A stale, expired or reused refresh token is rejected with 401 (TOKEN_INVALID or TOKEN_EXPIRED); a disabled account gets 403 ACCOUNT_DISABLED.
- **JWT access tokens** — 15-minute lifespan, stateless, HS256 signed with `SECRET_KEY` from the environment. Passwords, and nothing else, use Argon2.

## Database

- **PostgreSQL 16** with SQLAlchemy 2.0 (sync). All IDs are UUIDs.
- **Money is `numeric(10,2)`** and serialized as decimal strings in JSON. Enums are `varchar` with CHECK constraints.
- **Business timezone is `Asia/Kathmandu`** everywhere; DST-safe day bounds.
- **Version tokens** — `svc:v{N}:{scope}:{route}:{sha1}` keys with 60s TTL and `INCR svc:version` invalidation; fail-open `BYPASS`.
- **Snapshots** — service name/price frozen on the booking so admin edits never rewrite history.

## Deploy Topology

- **Single Render Docker web service** runs API + in-process worker (`RUN_WORKER_IN_API=true`).
- **Neon free Postgres** (project `dry-unit-22258955`, role `servicebook_owner`).
- **Vercel** hosts the React front-end; `vercel.json` proxies `/api/*` to Render so refresh cookies stay first-party.
- **WebSockets** go directly to Render via `VITE_WS_BASE_URL` — Vercel rewrites do not proxy WebSocket upgrades.
- **CORS_ORIGINS** set to the exact Vercel production domain plus localhost for dev.

## Demo Credentials

- Admin: `admin@servicebook.app` / `adminService`
- Customer: `customer@servicebook.app` / `CustomerService`
- These are intentionally easy-to-type; production deployments must set `ALLOW_WEAK_DEMO_CREDENTIALS=true` or supply custom passwords.

## Production Safety

- `Settings._production_safety` raises at startup when `ENVIRONMENT=production` if:
  - `SECRET_KEY` is weak or < 32 chars
  - `COOKIE_SECURE` is false
  - `CORS_ORIGINS` contains `*`
  - `SEED_ON_START` with weak demo passwords (unless `ALLOW_WEAK_DEMO_CREDENTIALS=true`)
  - `METRICS_ENABLED` without `METRICS_TOKEN`
