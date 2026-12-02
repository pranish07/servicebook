# Render deployment notes

ServiceBook can deploy to Render as a single Docker web service (API + in-process
worker) backed by an external PostgreSQL database, with the React frontend hosted
on Vercel. A larger production topology can still run the worker as a separate
service (see below).

## Live demo
- API: https://servicebook-api-vqr1.onrender.com
- Frontend: https://servicebook-sooty.vercel.app

## Backend API (web service)
- Runtime: Docker
- Dockerfile: `./backend/Dockerfile`
- Docker context: repository root (`.`)
- Start command: leave the Render "Docker Command" empty so the image's
  `CMD ["./docker-entrypoint.sh"]` is used. The entrypoint runs
  `alembic upgrade head` and then starts uvicorn on `$PORT`.
- Health check path: `/ready`
- Environment:
  - `ENVIRONMENT=production`
  - `DATABASE_URL` — PostgreSQL URL. `postgres://` and `postgresql://` are
    normalised to `postgresql+psycopg://` automatically.
  - `SECRET_KEY` — long random value.
  - `COOKIE_SECURE=true`
  - `CORS_ORIGINS` — comma-separated list of the exact frontend origins,
    e.g. `https://servicebook.vercel.app`.
  - `BUSINESS_TIMEZONE=Asia/Kathmandu`
  - `RUN_WORKER_IN_API=true` — runs the notification outbox loop inside the API
    process (no separate worker service needed for a demo).
  - `SEED_ON_START=true` only for a demo; set the seed passwords explicitly.
  - `EMAIL_BACKEND=console`
  - `RATE_LIMIT_ENABLED=true`
  - `DB_POOL_SIZE=5` (free instances have a small connection budget)
  - `ACCESS_TOKEN_TTL_MINUTES=15`

## Database
- Render Postgres works, but the free plan allows one active database per
  workspace. This deployment uses a free Neon PostgreSQL project instead.
- Copy the pooled or direct connection string into `DATABASE_URL` and append
  `?sslmode=require`.

## Worker (optional separate background worker)
- Runtime: Docker
- Dockerfile: `./backend/Dockerfile`
- Start command: `python -m app.worker.main`
- Env vars: same database/email settings as the API.
- If you run a dedicated worker, set `RUN_WORKER_IN_API=false` on the API.

## Frontend (Vercel)
- Framework preset: Vite
- Root directory: `frontend`
- Build command: `npm ci && npm run build`
- Output directory: `dist`
- WebSocket URL: `VITE_WS_BASE_URL=https://<render-api-service>.onrender.com`.
  Set it in the Vercel project environment, or commit it to
  `frontend/.env.production` (the current deployment does this) so the value is
  baked in at build time. Vercel rewrites do not proxy WebSocket upgrades, so the
  browser must connect to Render directly.
- `frontend/vercel.json` proxies `/api/*` to the Render service so refresh
  cookies stay first-party, and rewrites client-side routes to `index.html`.

## Notes
- Rotating refresh cookies require HTTPS; Render and Vercel provide TLS by
  default.
- Keep `CORS_ORIGINS` in sync with the final Vercel URL.
- Do not ship the default demo passwords to a real deployment.
