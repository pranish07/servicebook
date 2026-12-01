# Railway deployment notes

ServiceBook deploys to Railway with Docker Compose-ish service definitions:
one service for the API, one for the worker, one for the frontend, plus
Railway-managed PostgreSQL and Redis.

## API service
- Dockerfile: ./backend/Dockerfile
- Start command:
  `sh -c "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT"`
- Add PostgreSQL and Redis plugins; inject DATABASE_URL and REDIS_URL.
- Env: COOKIE_SECURE=true, CORS_ORIGINS=<railway frontend url>, SEED_ON_START=false.

## Worker service
- Dockerfile: ./backend/Dockerfile
- Start command: `python -m app.worker.main`

## Frontend service
- Dockerfile: ./frontend/Dockerfile (or static build)
- Build: `npm ci && npm run generate:api && npm run build`
- Env: VITE_API_BASE_URL=<railway api url>
- Start: `npx vite preview --host 0.0.0.0 --port $PORT` (or serve `dist` with nginx)

## Notes
- Railway gives each service a public domain; update CORS_ORIGINS accordingly.
- Enable HTTPS; refresh cookies must be secure.
- The frontend Dockerfile builds the Vite app and serves it with `vite preview`;
  for high traffic, put nginx in front (see nginx/nginx.conf).
