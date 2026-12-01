# Render deployment notes

ServiceBook deploys to Render as two web services (api + worker) and one
PostgreSQL database, plus Redis. Render does not natively run Compose, so each
service is configured independently from the same Dockerfiles.

## Backend API (web service)
- Runtime: Docker
- Dockerfile: ./backend/Dockerfile
- Build command: not needed (Dockerfile builds the image)
- Start command:
  `sh -c "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT"`
- Health check path: /ready
- Env vars: see .env.example; set COOKIE_SECURE=true, CORS_ORIGINS to your
  Render frontend URL, DATABASE_URL from the Render Postgres database,
  REDIS_URL from a Render Redis instance, SEED_ON_START=false.

## Worker (background worker)
- Runtime: Docker
- Dockerfile: ./backend/Dockerfile
- Start command: `python -m app.worker.main`
- Env vars: same database/redis/email settings as the API.

## Frontend (static site)
- Build command: `npm ci && npm run generate:api && npm run build`
- Publish directory: ./frontend/dist
- Set VITE_API_BASE_URL to your Render API URL (e.g.
  https://servicebook-api.onrender.com).
- The SPA must fall back to index.html for client-side routes (Render "Single
  Page App" redirect or a rewrite rule).

## Notes
- Rotating refresh cookies require HTTPS; Render provides TLS by default.
- Render Postgres provides a `postgres://` URL; the backend config normalises
  it to `postgresql+psycopg://` automatically.
- Do not enable SEED_ON_START with the default demo passwords in production.
