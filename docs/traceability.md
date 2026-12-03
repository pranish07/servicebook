# Traceability

This document maps the project requirements to implemented files, tests, and
verification status. Items marked **not covered** were not exercised in CI or in
the last local pass; the live deployment was checked manually by the author.

## Backend requirements

| Requirement                          | Implemented                          | Tests                      | Verified    |
| ------------------------------------ | ------------------------------------ | -------------------------- | ----------- |
| Python 3.12 in Docker                | backend/Dockerfile                   | —                          | config only |
| FastAPI + SQLAlchemy 2.0 sync        | app/main.py, app/db/                 | unit/integration           | 275 passed  |
| Alembic migrations                   | alembic/versions/0001_initial.py     | alembic check              | clean       |
| Pydantic v2 strict schemas           | \*/schemas.py (extra="forbid")       | integration                | passed      |
| PostgreSQL 16                        | docker-compose.yml (postgres:16.9)   | real PG :55432             | passed      |
| JWT access + rotating refresh        | app/modules/auth/                    | integration/test_auth.py   | passed      |
| RBAC Customer/Admin                  | require_roles                        | integration/test_rbac.py   | passed      |
| Strict layering                      | router/service/repository/models     | .importlinter              | documented  |
| 5 statuses + reopen                  | state_machine.py                     | test_state_machine.py      | passed      |
| Explicit reopen flow                 | service.reopen_booking               | test_bookings_lifecycle.py | passed      |
| FOR UPDATE + peak_concurrency        | capacity.py, repository.py           | concurrency tests          | passed      |
| Idempotency-Key                      | Idempotency-Key header               | test_bookings_create.py    | passed      |
| Duplicate prevention                 | find_duplicate                       | integration                | passed      |
| Cancellation windows                 | policy.py                            | test_policy.py             | passed      |
| Timezone Asia/Kathmandu              | config + availability.py             | test_availability.py       | passed      |
| Service snapshots                    | service_name_snapshot/price_snapshot | schemas                    | passed      |
| Delete vs deactivate                 | delete_service (409 if booked)       | test_services.py           | passed      |
| Redis cache + version token          | app/core/cache.py                    | test_cache.py              | passed      |
| X-Cache header                       | cache + routers                      | integration                | passed      |
| Notification outbox                  | notifications email columns + worker | test_notifications.py      | passed      |
| WS first-message auth + Redis bridge | app/realtime/                        | test_realtime.py           | passed      |
| Refresh tokens                       | auth/refresh rotation                | integration/test_auth.py   | passed      |
| Broad pytest suite + coverage gate   | tests/ (275 tests)                   | coverage 91.10% ≥ 85%      | passed      |
| Coverage gate 85%                    | pyproject.toml addopts               | CI                         | passed      |

## Frontend requirements

| Requirement                | Implemented                                                           | Tests           | Verified  |
| -------------------------- | --------------------------------------------------------------------- | --------------- | --------- |
| 16 pages / 17 routes       | src/pages/ (16 page components incl. DashboardPage, 17 route entries) | —               | typecheck |
| Strict TypeScript          | tsconfig strict + noUncheckedIndexedAccess                            | tsc -b          | pass      |
| Tailwind + Radix           | tailwind.config.ts + @radix-ui                                        | lint            | pass      |
| TanStack Query             | queryClient, useQuery/useMutation                                     | —               | build     |
| RHF + Zod                  | react-hook-form + zodResolver                                         | —               | build     |
| URL-synced filters         | filters.ts (withFilters)                                              | filters.test.ts | pass      |
| Single-flight refresh      | lib/api.ts refreshSession                                             | api.test.ts     | pass      |
| Realtime hook              | RealtimeProvider                                                      | —               | build     |
| Loading/error/empty states | Skeleton/ErrorState/EmptyState                                        | —               | build     |
| Accessible responsive UI   | aria labels, focus-visible, skip link                                 | —               | lint      |
| Frontend tests             | vitest 44 tests                                                       | test:run        | 44 passed |

## Infrastructure requirements

| Requirement                    | Implemented                             | Verified  |
| ------------------------------ | --------------------------------------- | --------- |
| Dockerfiles (backend/frontend) | backend/Dockerfile, frontend/Dockerfile | —         |
| docker-compose.yml             | docker-compose.yml                      | config -q |
| nginx config                   | nginx/nginx.conf                        | config -q |
| .env.example                   | .env.example                            | —         |
| CI workflow                    | .github/workflows/ci.yml                | —         |
| Deployment configs             | deploy/ (README, render, railway)       | —         |
| OpenAPI export                 | backend/openapi.json (25 paths)         | exported  |
| Frontend API types             | src/types/openapi.d.ts                  | generated |

## Not covered by CI

- Docker Compose `up --build` is not exercised in CI; compose files are
  validated for syntax only.
- No browser end-to-end tests.
- No load or chaos tests.
- The live deployment exists and was checked manually by the author:
  - Frontend: https://servicebook-sooty.vercel.app
  - API: https://servicebook-api-vqr1.onrender.com
  - Health: https://servicebook-api-vqr1.onrender.com/ready
- Screenshots are in `docs/screenshots/`.

## Evidence location

- Backend coverage report: `backend/.pytest_cache/` / terminal output (91.10%)
- Frontend build: `frontend/dist/`
- OpenAPI: `backend/openapi.json`
- Compose validation: `docker compose config -q` (all three files valid)
