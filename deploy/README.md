# ServiceBook deployment checklist
#
# This repo is designed to deploy on any platform that runs Docker Compose
# (Render, Railway, Fly.io, a VPS, ECS, etc.). Docker Desktop/WSL was
# unavailable in this session, so `docker compose up` could not be smoke-tested
# here; the files below are the authoritative spec and have been validated by
# `docker compose config -q` where possible.

## 1. Prerequisites
- Docker + Compose v2
- A domain pointed at your host (for cookie_secure + CORS)
- SMTP credentials (or keep EMAIL_BACKEND=console for dev only)

## 2. Configure
cp .env.example .env
# Edit .env: set SECRET_KEY, COOKIE_SECURE=true, CORS_ORIGINS to your domain,
# SEED_ON_START=false, SMTP_* values, METRICS_TOKEN if exposing /metrics.

## 3. Run (development)
docker compose up --build
# Backend API:  http://localhost:8000
# Frontend:     http://localhost:5173
# OpenAPI docs: http://localhost:8000/docs

## 4. Run (production with nginx)
docker compose -f docker-compose.yml -f docker-compose.nginx.yml up --build
# Public entrypoint: http://localhost:8080

## 5. Migrations (manual if SEED_ON_START is off)
docker compose exec backend alembic upgrade head

## 6. Seed (demo data, idempotent)
docker compose exec backend python -m app.scripts.seed

## 7. Verification
curl -fsS http://localhost:8000/ready
curl -fsS http://localhost:8080/health
curl -fsS -o /dev/null -w "%{http_code}\n" http://localhost:8080/

## 8. CI
GitHub Actions `.github/workflows/ci.yml` runs lint, typecheck, tests, and build
on every push/PR to main. It also validates `docker compose config -q`.

## Notes
- Rotating refresh tokens are HttpOnly cookies; set COOKIE_SECURE=true behind
  HTTPS and keep CORS_ORIGINS to your exact origins (no wildcard in prod).
- The notification outbox worker runs as its own container (`worker` service).
- Redis is required in production for the cache version-token invalidation and
  the WebSocket Redis bridge.
- PostgreSQL data lives in the `servicebook_postgres_data` named volume.
