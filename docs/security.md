# Security

ServiceBook defends in depth: short-lived tokens, rotating refresh cookies,
server-side business rules, rate limiting, lockout, security headers, and a
production-safe configuration validator.

## Authentication

### Access tokens

- JWT signed with `SECRET_KEY`, 15-minute TTL (configurable 1–1440 min).
- Stored in memory only by the frontend; not in a cookie.
- Included as `Authorization: Bearer <token>`.

### Refresh tokens

- Opaque random token, SHA-256-hashed in the DB.
- HttpOnly, SameSite=Lax cookie named `sb_refresh`, path `/api/v1/auth`.
- TTL 7 days (configurable 1–90 days).
- **Rotation**: every `/auth/refresh` issues a new token and revokes the old one.
- **Replay detection**: presenting a rotated token revokes the entire token family
  (all tokens sharing the `family_id`).
- Missing cookie → 401 `TOKEN_MISSING`.

### Browser-request guard

`/auth/refresh` and `/auth/logout` require:

- `X-Requested-With: XMLHttpRequest`
- An `Origin` header matching an allowed CORS origin (or absent)

This mitigates cross-site request forgery on the rotating cookie.

## Authorization (RBAC)

- `CUSTOMER`: self-registers; can only create/cancel/read their own bookings.
- `ADMIN`: user directory, service CRUD, all bookings, stats, status changes,
  reopen.
- Role is stored uppercase, enforced by `require_roles(UserRole.X)` dependencies.
- Self-registration always forces `CUSTOMER`; the `role` field is not accepted.

## Session and lockout

- Failed logins increment `users.failed_login_attempts`; after five failures
  the account is locked through `users.locked_until`.
- Repeated failures lock the account (`ACCOUNT_LOCKED`, 423) with a
  `Retry-After` window.
- Refresh tokens older than 7 days are cleaned up by the outbox worker.
- `last_login_at` updated on successful login.

## Rate limiting

In-memory token-bucket (`RateLimiter`) per endpoint+IP:

- register: 5/hr
- login: 10/min
- refresh: 30/min
- booking create: 20/min per customer
- Disabled in tests (`RATE_LIMIT_ENABLED=false`).

## Request size and headers

- Body limit `MAX_REQUEST_BODY_BYTES` (default 1 MiB).
- `RequestIDMiddleware` sets `X-Request-ID` on every response.
- `SecurityHeadersMiddleware` (API) sets `Cache-Control: no-store`,
  `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and
  `Strict-Transport-Security` in production.
- `X-Frame-Options: DENY` and the Content-Security-Policy live only in
  `nginx/nginx.conf` (the Docker path), not in the API middleware.
- `frontend/vercel.json` adds `X-Content-Type-Options: nosniff`,
  `X-Frame-Options: DENY` and `Referrer-Policy: strict-origin-when-cross-origin`
  to Vercel responses; these take effect on the next Vercel deploy.
- CORS with credentials; origins from `CORS_ORIGINS` (no wildcard in prod).

Known limitation: the Vercel-hosted frontend still has no
Content-Security-Policy. A CSP is not added until its `connect-src` can be
tested against the live API and WebSocket origins.

## Production configuration validator

`Settings._production_safety` raises at startup when `ENVIRONMENT=production` if:

- `SECRET_KEY` is weak or < 32 chars
- `COOKIE_SECURE` is false
- `CORS_ORIGINS` contains `*`
- `SEED_ON_START` with demo passwords (`adminService` / `CustomerService`)
  unless `ALLOW_WEAK_DEMO_CREDENTIALS=true` is set explicitly
- `METRICS_ENABLED` without `METRICS_TOKEN`

## Managed database URLs

Bare `postgres://` / `postgresql://` URLs (Render, Railway, Heroku) are
normalised to `postgresql+psycopg://` so SQLAlchemy uses the psycopg v3 driver.

## Error handling

Single envelope `{"error": {code, message, details, request_id}}`. Codes are
stable; messages may change. HTTP statuses:

- 400 BadRequest, 401 Unauthorized, 403 Forbidden, 404 NotFound,
- 409 Conflict (capacity, duplicates, transitions, version), 422 Unprocessable
  (validation, idempotency mismatch), 423 Locked, 429 RateLimited.

Errors never include stack traces or internal SQL.

## Threat model & residual risks

| Threat                       | Mitigation                                   | Residual                     |
| ---------------------------- | -------------------------------------------- | ---------------------------- |
| Stolen refresh token         | HttpOnly, rotation, family revocation        | Token valid until use/expiry |
| CSRF on refresh cookie       | X-Requested-With + Origin check              | None significant             |
| Concurrent double-booking    | `FOR UPDATE` + sweep line                    | Serialised per service       |
| Replay of idempotent request | Payload fingerprint, replay detection        | None                         |
| Cache poisoning              | Version-token invalidation, fail-open BYPASS | Stale data up to TTL         |
| WS message spoofing          | First-message JWT auth per socket            | Events are hints only        |

## Checklist for production

- [ ] `SECRET_KEY` unique, ≥32 chars
- [ ] `COOKIE_SECURE=true` (HTTPS)
- [ ] `CORS_ORIGINS` exact origins, no wildcard
- [ ] `SEED_ON_START=false` or changed seed passwords
- [ ] `METRICS_TOKEN` set if `/metrics` exposed
- [ ] Redis reachable (cache + realtime bridge)
- [ ] Database backups enabled
- [ ] `/metrics` behind the token
