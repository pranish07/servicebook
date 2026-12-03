# Architecture

ServiceBook is a service booking and order management system. This document
describes the system design, layering, data flow, and operational concerns.

## Goals

- Server-side enforcement of every business rule (never trust the client).
- Strict module layering so each file has one job.
- Concurrency-safe capacity with per-service row locks.
- Observable, operable production service (health/ready/metrics, structured
  logs, request IDs, versioned cache).
- Real-time updates without making correctness depend on message delivery.

## Tech stack

| Layer      | Choice                                      | Rationale                                                     |
| ---------- | ------------------------------------------- | ------------------------------------------------------------- |
| API        | FastAPI + Python 3.12                       | Async-ready, Pydantic v2 validation, excellent OpenAPI        |
| DB         | PostgreSQL 16                               | `FOR UPDATE`, CHECK constraints, enums as varchar             |
| Migrations | Alembic                                     | Versioned schema, `alembic check` in CI                       |
| Validation | Pydantic v2                                 | Strict models, `extra="forbid"`, Decimal money                |
| Cache      | Redis 7 + fakeredis (tests)                 | Version-token keys, TTL, fail-open BYPASS                     |
| Realtime   | WebSocket + Redis pub/sub                   | First-message auth, best-effort delivery                      |
| Auth       | PyJWT + rotating refresh                    | Short access tokens, opaque refresh cookie, family revocation |
| Frontend   | React 18 + Vite + TypeScript                | Strict TS, fast dev server                                    |
| UI         | Tailwind + Radix + TanStack Query + RHF/Zod | Accessible, responsive, cached server state                   |
| Tests      | pytest + vitest                             | Real Postgres for backend; fakeredis for cache                |
| CI/CD      | GitHub Actions                              | Lint, typecheck, tests, build, compose config check           |

## Data model

See [data-model.md](data-model.md) for tables, columns, constraints and indexes,
and [ER-diagram.md](ER-diagram.md) for the Mermaid entity-relationship diagram.

## Module layering

Every backend module is split into five files:

```
router.py    FastAPI endpoints: parse input, call service, set headers/cookies
schemas.py   Pydantic v2 request/response contracts (extra="forbid")
service.py   Business rules: transitions, capacity, idempotency, invalidation
repository.py SQL queries only, transaction-scoped
models.py    SQLAlchemy 2.0 declarative models, constraints, enums
```

Pure modules contain no framework or DB code:

- `app/modules/bookings/state_machine.py` — the 5×5 transition matrix and denial
  reasons
- `app/modules/bookings/capacity.py` — peak-concurrency sweep line
- `app/modules/bookings/policy.py` — cancellation window policy
- `app/modules/services/availability.py` — slot generation in Asia/Kathmandu

Layering is enforced by `.importlinter` contracts (`make check` does not run it
by default, but it is committed as documentation of intent).

## Data flow

### Booking creation

1. Customer POSTs `/api/v1/bookings` with an optional `Idempotency-Key`.
2. Router authenticates (customer role), rate-limits, calls `service.create_booking`.
3. Service validates the idempotency key, takes `SELECT ... FOR UPDATE` on the
   service row, checks `is_active`, lead time, advance window, duplicates, and
   peak concurrency (`existing + new <= capacity`).
4. On success, inserts the booking with a snapshot of service name/price, appends
   a `BookingStatusHistory` row (`CREATED_BY_CUSTOMER`), commits.
5. Cache invalidated (`INCR svc:version`); realtime event published
   best-effort after commit.

### Admin status change

1. Admin PATCHes `/api/v1/admin/bookings/{id}/status` with `expected_version`
   for optimistic concurrency.
2. Service locks the booking, rejects `VERSION_CONFLICT` if versions differ,
   runs `assert_transition` for the admin actor, applies status-specific rules
   (cancellation reason ≥10 chars, PENDING unreachable directly), increments
   version, appends history, commits.
3. Cache + realtime invalidated.

### Realtime

1. Client opens WebSocket `/api/v1/ws`, sends `{type: "auth", token}` as the
   first message (5s timeout).
2. Server decodes the JWT, loads the user, registers the socket in the hub
   (max 5 per user).
3. Services publish events to an in-process hub; a background Redis subscriber
   bridges events across API containers.
4. Clients treat events as hints: invalidate TanStack Query keys and refetch.
   Correctness never depends on delivery.

## Caching

- Keys: `svc:v{version}:{scope}:{route}:{sha1(sorted params)}`
- TTL: 60s (listings), 30s (stats)
- Miss/skip: `X-Cache: MISS` / `X-Cache: HIT`
- Fail-open: `X-Cache: BYPASS` when Redis is unavailable
- Invalidation: `INCR svc:version` bumps the version token, invalidating all
  keys at once; performed after commit for booking mutations.

## Operational endpoints

| Endpoint         | Purpose                                 | Auth              |
| ---------------- | --------------------------------------- | ----------------- |
| `/health`        | Liveness                                | none              |
| `/ready`         | Readiness (DB required, Redis optional) | none              |
| `/metrics`       | Prometheus                              | `X-Metrics-Token` |
| `/docs`          | OpenAPI UI                              | none              |
| `/api/v1/auth/*` | Register/login/refresh/logout/me        | mixed             |

## Security boundaries

- Access tokens: short-lived JWT, in memory only on the client.
- Refresh tokens: opaque, HttpOnly, SameSite=Lax cookie `sb_refresh` on path
  `/api/v1/auth`; rotation on every use; replay revokes the family.
- Sensitive mutating endpoints require `X-Requested-With: XMLHttpRequest` and an
  allowed `Origin`.
- Production config rejects weak secrets, wildcard CORS, insecure cookies, and
  unchanged seed passwords.
- Errors use a single envelope `{"error": {code, message, details, request_id}}`;
  messages never leak internals.

## Deployment

Live topology:

- **Vercel** hosts the React frontend. `frontend/vercel.json` rewrites `/api/*`
  to the Render service so refresh cookies stay first-party, and adds
  `X-Content-Type-Options`, `X-Frame-Options` and `Referrer-Policy` headers.
- **Render** runs one Docker web service with the API and an in-process
  notification worker. Health check path: `/ready`.
- **Neon** provides the free PostgreSQL database.
- **WebSockets** connect directly to Render through `VITE_WS_BASE_URL`. Vercel
  rewrites cannot proxy WebSocket upgrades.

Local and CI:

- Docker Compose (dev + prod with nginx): `docker-compose.yml`,
  `docker-compose.nginx.yml`, `docker-compose.test.yml`
- CI: GitHub Actions (lint, typecheck, pytest, vitest, build, `compose config -q`)
- Platform notes: `deploy/render.md`, `deploy/railway.md`
