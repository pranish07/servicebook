# Screenshots

This directory is intentionally empty in this session.

Real screenshots of the running ServiceBook frontend could not be captured
because:

- Docker Desktop/WSL (Linux engine) was unavailable, so `docker compose up`
  could not be run to produce a live frontend/backend stack.
- No cloud credentials were available for a real Render/Vercel deployment.

All UI work was verified instead through:
- TypeScript typecheck (`tsc -b`)
- ESLint (`npm run lint`)
- Prettier format check (`npm run format:check`)
- Production Vite build (`npm run build`, 622 kB bundle)
- Vitest unit suite (**33 passed**)

To capture screenshots locally once Docker is available:

```bash
docker compose up --build   # backend :8000, frontend :5173
# then open http://localhost:5173 and capture each page
```
