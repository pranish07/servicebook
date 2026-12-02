# ServiceBook

ServiceBook is a service booking and order management system: a **FastAPI +
PostgreSQL** backend, a **React/Vite** frontend, Docker/CI/CD configs, a broad
test suite, and full documentation.

## What it does

Customers browse a catalogue of home services, check live availability in the
business timezone (Asia/Kathmandu), and request bookings. Administrators
confirm, start, complete, or cancel bookings through a state machine with
capacity enforced by per-service row locks and a peak-concurrency sweep line.
Every mutation is audited in a status history, cancellations respect a
configurable window, and rotating refresh tokens keep sessions secure.

## Architecture in one picture

```
┌─────────────┐      HTTPS/WSS        ┌──────────────────┐
│  React/Vite │◀─────────────────────▶│  nginx (8080)    │
│  (port 5173 │      /api, /ws        │  reverse proxy   │
│   dev)      │                       │                  │
└─────────────┘                       └────────┬─────────┘
                                               │
┌─────────────┐      HTTP              ┌──────▼─────────┐
│  FastAPI    │◀─────────────────────▶│  uvicorn:8000  │
│  backend    │                       │  API + worker  │
└──────┬──────┘                       └──────┬─────────┘
       │ SQLAlchemy 2.0 (sync)             │
       ▼                                     ▼
┌─────────────┐                     ┌─────────────┐
│ PostgreSQL 16│                   │  Redis 7    │
│ servicebook │                   │ cache, WS   │
└─────────────┘                     │ bridge      │
                                   └─────────────┘
```

## Strict layering (backend)

Every module follows `router.py` → `schemas.py` → `service.py` → `repository.py`
→ `models.py`. Routers parse and marshal only; services own business rules;
repositories own SQL; models own the schema. Pure modules (`capacity.py`,
`policy.py`, `availability.py`, `state_machine.py`) contain zero framework or
DB code.

## Requirements snapshot

| Area | What's enforced |
|------|-----------------|
| Auth | JWT access (15 min) + opaque rotating refresh cookies, HttpOnly/SameSite, `X-Requested-With` + origin check, lockout after failures |
| RBAC | Customer self-registers; Admin manages users/services/bookings |
| Bookings | 5 statuses, PENDING→CONFIRMED→IN_PROGRESS→COMPLETED or →CANCELLED; explicit admin reopen flow |
| Capacity | `FOR UPDATE` per service + peak-concurrency sweep line; per-service `capacity` |
| Idempotency | `Idempotency-Key` header, replay-safe, payload fingerprint |
| Duplicates | Same customer/service/start rejected |
| Cancellations | Customer: PENDING anytime; CONFIRMED within window; Admin: min 10-char reason |
| Timezone | `Asia/Kathmandu` everywhere; DST-safe day bounds |
| Snapshots | Service name/price frozen on the booking |
| Delete vs deactivate | Only never-booked services can be deleted; else deactivate |
| Cache | Version-token keys `svc:v{N}:{scope}:{route}:{sha1}`, TTL 60s, fail-open BYPASS, `INCR svc:version` invalidation |
| Notifications | Outbox table, retry/backoff, console or SMTP backend |
| Realtime | WebSocket first-message auth, Redis bridge, live booking updates |
| Ops | `/health`, `/ready`, `/metrics` (token-protected), request IDs, security headers, body limit, rate limiting |

## Quick start (local, no Docker)

```bash
# 1. Start PostgreSQL 16 on 127.0.0.1:55432 (portable PG at %TEMP%\pg16 on Windows)
#    Create databases: servicebook, servicebook_test; user servicebook/servicebook

# 2. Backend
cd backend
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"
# copy backend/.env, adjust DATABASE_URL to port 55432
.venv/Scripts/alembic upgrade head
.venv/Scripts/python -m app.scripts.seed   # optional demo data
.venv/Scripts/python -m uvicorn app.main:app --reload

# 3. Frontend
cd frontend
npm ci
npm run dev   # http://localhost:5173, proxies /api to localhost:8000
```

Demo accounts (seed; also shown on the login page):
- Admin: `admin@servicebook.app` / `adminService`
- Customer: `customer@servicebook.app` / `CustomerService`

## Verified gates (local run)

- Backend: **275 passed**, coverage **91.10%** (gate 85%)
- `ruff check`, `ruff format --check`, `mypy app` — all pass
- Frontend: **33 tests passed**, lint, format:check, typecheck, production build — all pass
- `docker compose config -q` — all compose files valid

Docker engine smoke test, real Render/Vercel deployment, and real screenshots
were not possible in this session (no Docker Linux engine/WSL, no cloud
credentials). See `docs/` for the full set and `deploy/` for platform notes.

## Repository map

```
backend/          FastAPI app, Alembic migrations, tests
frontend/         React + Vite + TypeScript + Tailwind + Radix
docs/             Architecture, data model, API, security, testing, ADRs,
                  traceability, demo script, interview prep
deploy/           Render + Railway platform notes
nginx/            Production reverse proxy
.github/          CI workflow
```

## License

Demonstration project. See `docs/traceability.md` for the
requirements-to-implementation mapping.
