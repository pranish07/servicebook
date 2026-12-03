# ADR 0002 — JWT access tokens + opaque rotating refresh cookies

**Status:** Accepted  
**Date:** 2026-12-01

## Context

We needed stateless API authentication plus long-lived sessions that can be
revoked. Pure JWT refresh tokens are hard to revoke; pure opaque sessions
require DB lookups on every request.

## Decision

- Access token: short-lived JWT (15 min), in memory only.
- Refresh token: opaque random string, SHA-256-hashed in DB, HttpOnly SameSite
  cookie `sb_refresh` on `/api/v1/auth`.
- Rotation: every refresh issues a new token and revokes the old one.
- Replay: presenting a rotated token revokes the whole `family_id`.
- Browser-request guard: `X-Requested-With` + allowed `Origin` on refresh/logout.

## Consequences

- CSRF resistance on the refresh cookie; revocable sessions; short access-token
  blast radius.

* Clients must store the access token in memory (cleared on tab close).
* Refresh endpoints cannot be called from plain `fetch` without the headers.

## Related

Security doc (threat model).
