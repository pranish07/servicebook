# ServiceBook

ServiceBook is a service booking and order management system: a **FastAPI +
PostgreSQL** backend, a **React/Vite** frontend, Docker/CI/CD configs, a broad
test suite, and full documentation.

## Live demo

- Frontend: https://servicebook-sooty.vercel.app
- API: https://servicebook-api-vqr1.onrender.com
- Swagger: https://servicebook-api-vqr1.onrender.com/docs
- Health: https://servicebook-api-vqr1.onrender.com/ready

The API runs on a free Render instance that sleeps when idle, so the first
request can take up to about a minute. Open the `/ready` URL first to wake it
before signing in.

Demo accounts, for review only:

| Role     | Email                      | Password          |
| -------- | -------------------------- | ----------------- |
| Admin    | `admin@servicebook.app`    | `adminService`    |
| Customer | `customer@servicebook.app` | `CustomerService` |

## Demo video

- Part 1: https://drive.google.com/file/d/1RiJ4MjgpYHU2RxmapQPD6_BkrrT8VG12/view?usp=sharing
- Part 2: https://drive.google.com/file/d/1b-VMK4LNiPaEUohf91jioIEhfcP0iDqb/view?usp=sharing

## What it does

Customers browse a catalogue of home services, check live availability in the
business timezone (Asia/Kathmandu), and request bookings. Administrators
confirm, start, complete, or cancel bookings through a state machine with
capacity enforced by per-service row locks and a peak-concurrency sweep line.
Every mutation is audited in a status history, cancellations respect a
configurable window, and rotating refresh tokens keep sessions secure.

## Architecture in one picture

Local/Docker topology (the live deployment uses Vercel, Render, Neon and no
nginx, as described under [Deployment](#deployment)):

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

| Area                 | What's enforced                                                                                                                     |
| -------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| Auth                 | JWT access (15 min) + opaque rotating refresh cookies, HttpOnly/SameSite, `X-Requested-With` + origin check, lockout after failures |
| RBAC                 | Customer self-registers; Admin manages users/services/bookings                                                                      |
| Bookings             | 5 statuses, PENDING→CONFIRMED→IN_PROGRESS→COMPLETED or →CANCELLED; explicit admin reopen flow                                       |
| Capacity             | `FOR UPDATE` per service + peak-concurrency sweep line; per-service `capacity`                                                      |
| Idempotency          | `Idempotency-Key` header, replay-safe, payload fingerprint                                                                          |
| Duplicates           | Same customer/service/start rejected                                                                                                |
| Cancellations        | Customer: PENDING anytime; CONFIRMED within window; Admin: min 10-char reason                                                       |
| Timezone             | `Asia/Kathmandu` everywhere; DST-safe day bounds                                                                                    |
| Snapshots            | Service name/price frozen on the booking                                                                                            |
| Delete vs deactivate | Only never-booked services can be deleted; else deactivate                                                                          |
| Cache                | Version-token keys `svc:v{N}:{scope}:{route}:{sha1}`, TTL 60s, fail-open BYPASS, `INCR svc:version` invalidation                    |
| Notifications        | Outbox columns on `notifications`, retry/backoff, console or SMTP backend                                                           |
| Realtime             | WebSocket first-message auth, Redis bridge, live booking updates                                                                    |
| Ops                  | `/health`, `/ready`, `/metrics` (token-protected), request IDs, security headers, body limit, rate limiting                         |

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

## Pages and routes

Customer and shared screens:

- `/login` and `/register` — authentication.
- `/dashboard` — customer dashboard with bookings by status and the next appointments.
- `/services` — browse and filter the catalogue.
- `/services/:serviceId` — service detail, availability and booking form.
- `/bookings` — My bookings with URL-synced status, date and sort filters.
- `/bookings/:bookingId` — booking detail, status history and cancellation.
- `/notifications` — notification inbox.
- `/profile` — account details.
- `/forbidden` — permission error screen; unknown URLs show the not-found page.

Admin screens:

- `/admin` — dashboard with counts, revenue and top services.
- `/admin/bookings` and `/admin/bookings/:bookingId` — booking queue and detail.
- `/admin/services` — service catalogue management.
- `/admin/users` — user directory.

## Verified gates

These are the last recorded local results. The frontend gates were re-run in
this pass; the backend suite was not.

- Backend: **275 passed**, coverage **91.10%** (gate 85%). Last verified by the
  author, not re-run in this pass.
- `ruff check`, `ruff format --check`, `mypy app` — pass. Last verified by the
  author, not re-run in this pass.
- Frontend: **44 tests passed**, lint, format:check, typecheck, production build
  — pass. Re-run in this pass.
- Docker Compose files are validated for syntax in CI (`docker compose config
-q`). The deployed stack was verified manually by the author.
- `docker compose up` is not exercised in CI.

## Known limitations

- No browser end-to-end tests.
- No load or chaos tests.
- The rate limiter is in memory and therefore per instance.
- No email verification or password reset flow.
- `docker compose up` is not exercised in CI; only compose syntax is checked.
- Free-tier cold starts: the API can take up to about a minute to wake.
- The demo accounts are public and use simple passwords. Change or disable the
  admin password after review.

## Deployment

- **Vercel** hosts the React frontend. `frontend/vercel.json` rewrites `/api/*`
  to the Render service so refresh cookies stay first-party, and adds
  `X-Content-Type-Options`, `X-Frame-Options` and `Referrer-Policy` headers.
- **Render** runs one Docker web service with the API and an in-process
  notification worker. Health check path: `/ready`.
- **Neon** provides the free PostgreSQL database.
- **WebSockets** connect directly to Render. Vercel rewrites cannot proxy
  WebSocket upgrades.

See `deploy/render.md` for the full platform notes.

## Screenshots

Screenshots live in docs/screenshots/.

### Customer

| Screen                   | Image                                                                      |
| ------------------------ | -------------------------------------------------------------------------- |
| Customer dashboard       | ![Customer dashboard](docs/screenshots/16-customer-dashboard.PNG)          |
| Login                    | ![Login](docs/screenshots/01-login.png)                                    |
| Register                 | ![Register](docs/screenshots/02-register.png)                              |
| Browse services          | ![Browse services](docs/screenshots/03-services-list.PNG)                  |
| Service detail and slots | ![Service detail and slots](docs/screenshots/04-services-detail-slots.PNG) |
| Booking form             | ![Booking form](docs/screenshots/05-booking-form.PNG)                      |
| Booking created          | ![Booking created](docs/screenshots/06-booking-created.PNG)                |
| My bookings              | ![My bookings](docs/screenshots/07-my-bookings.PNG)                        |
| Booking detail           | ![Booking detail](docs/screenshots/08-booking-detail.PNG)                  |

### Admin

| Screen               | Image                                                                 |
| -------------------- | --------------------------------------------------------------------- |
| Admin dashboard      | ![Admin dashboard](docs/screenshots/09-admin-dashboard.PNG)           |
| Booking queue        | ![Booking queue](docs/screenshots/10-admin-bookings.PNG)              |
| Admin booking detail | ![Admin booking detail](docs/screenshots/11-admin-booking-detail.PNG) |
| Services             | ![Services](docs/screenshots/12-admin-services.PNG)                   |
| Service form         | ![Service form](docs/screenshots/13-admin-service-form.PNG)           |
| Users                | ![Users](docs/screenshots/14-admin-users.PNG)                         |

### Errors

| Screen    | Image                                                 |
| --------- | ----------------------------------------------------- |
| Forbidden | ![Forbidden](docs/screenshots/15-error-forbidden.PNG) |

## Documentation index

- [Architecture](docs/architecture.md)
- [Design decisions](docs/decisions.md)
- [Data model](docs/data-model.md)
- [ER diagram](docs/ER-diagram.md)
- [API specification](docs/api.md)
- [Security](docs/security.md)
- [Testing](docs/testing.md)
- [Traceability](docs/traceability.md)
- [Demo script](docs/demo-script.md)
- [Deployment notes](deploy/render.md)
- [Architecture decision records](docs/adr/)

## Repository map

```
backend/          FastAPI app, Alembic migrations, tests
frontend/         React + Vite + TypeScript + Tailwind + Radix
docs/             Architecture, decisions, data model, ER diagram, API,
                  security, testing, traceability, demo script, ADRs
deploy/           Render and Vercel deployment notes
nginx/            Production reverse proxy
.github/          CI workflow
```

## License

Demonstration project. See `docs/traceability.md` for the
requirements-to-implementation mapping.
