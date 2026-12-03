# Testing

ServiceBook has two test suites: a broad backend pytest suite (real PostgreSQL)
and a frontend vitest suite (jsdom). Coverage gates are enforced in CI.

## Backend (pytest)

### Location

`backend/tests/` — `conftest.py`, `support.py`, `unit/`, `integration/`,
`concurrency/`.

### How to run

```bash
cd backend
# PostgreSQL 16 on 127.0.0.1:55432, databases servicebook + servicebook_test
.venv/Scripts/pytest -q
```

Coverage runs automatically via `pyproject.toml` `addopts`:
`--cov=app --cov-report=term-missing --cov-fail-under=85`

### Environment overrides (test)

| Variable                 | Value                                                                           |
| ------------------------ | ------------------------------------------------------------------------------- |
| DATABASE_URL             | `postgresql+psycopg://servicebook:servicebook@127.0.0.1:55432/servicebook_test` |
| REDIS_URL                | `""` (fakeredis injected)                                                       |
| RATE_LIMIT_ENABLED       | `false`                                                                         |
| DB_POOL_SIZE             | `20`                                                                            |
| ACCESS_TOKEN_TTL_MINUTES | `240`                                                                           |
| SECRET_KEY               | long test secret                                                                |
| COOKIE_SECURE            | `false`                                                                         |
| CORS_ORIGINS             | `http://localhost:5173`                                                         |

### Fixtures (conftest.py)

- Alembic `upgrade head` then table truncation between tests
- Frozen clock (`datetime.now(UTC)` truncated to the minute)
- fakeredis cache, `NoopPublisher` (except realtime tests)
- Clients: `client`, `raw_client`, `realtime_client`
- Factories + auth helpers (`support.py`)

### Suite composition

- Unit: state machine 5×5, capacity sweep, cancellation boundaries,
  availability/timezone/DST, password/JWT/config, cache keys/HIT/MISS/BYPASS,
  pagination/time/rate limiting
- Integration: auth (21), RBAC matrix, users, services CRUD/filters/cache,
  booking creation/validation/idempotency, lifecycle/reopen, admin list/stats +
  query count, notifications/worker, errors/middleware/ops, WebSocket realtime
- Concurrency (real threads/barriers): capacity 1×20, 3×10, 10-thread
  idempotency, confirm-vs-cancel, reopen-vs-create

### Results (last local run by the author)

- **275 passed**
- Coverage **91.10%** (gate 85%)
- `ruff check`, `ruff format --check`, `mypy app` — pass

## Frontend (vitest)

### Location

`frontend/src/**/*.test.{ts,tsx}`, `src/test/setup.ts`

### How to run

```bash
cd frontend
npm run test:run        # vitest run
npm run test:coverage   # with v8 coverage
```

### Coverage thresholds

lines 60%, functions 55%, branches 50%, statements 60%

### Tests written

- `format.test.ts` — money, timezone dates, durations, clock times, initials
- `filters.test.ts` — URL param parsing, statuses, roles, withFilters immutability
- `navigation.test.ts` — safeNextPath open-redirect guard
- `api.test.ts` — single-flight refresh, retry-on-401, error envelope, login token
- `queryClient.test.ts` — retry policy for 4xx vs 5xx
- `pagination.test.tsx` — range, disabled states, page emission
- `status-badge.test.tsx` — known/unknown status rendering
- `booking-count-cards.test.tsx` — filter callback, link variant, five defaults
- `DashboardPage.test.tsx` — counts and links, upcoming bookings, empty, error/retry, admin redirect
- `AuthProvider.test.ts` — `homeForRole` for admin, customer and unknown role

### Results

Re-run in this pass.

- **44 passed** across 10 files
- lint, format:check, typecheck, production build — all pass

## CI

`.github/workflows/ci.yml` runs on every push/PR to `main`:

1. Backend: lint → mypy → pytest with coverage against real Postgres 16 + Redis
2. Frontend: lint → format:check → typecheck → vitest → production build
3. Compose: `docker compose config -q` (syntax check)

## What is not covered by CI

- The live deployment exists (frontend
  https://servicebook-sooty.vercel.app, API
  https://servicebook-api-vqr1.onrender.com) and was checked manually by the
  author.
- Docker Compose build and smoke are not exercised in CI; CI validates compose
  syntax with `docker compose config -q`.
- No browser end-to-end tests.
- No load or chaos tests.
