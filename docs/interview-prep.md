# Interview prep

ServiceBook — talking points for architecture, backend, and frontend interviews.

## Elevator pitch
A service booking system: FastAPI/PostgreSQL backend + React/Vite frontend.
Customers book home-service slots in Asia/Kathmandu time; administrators manage
the full lifecycle with server-side capacity enforcement, rotating refresh
tokens, a version-token cache, outbox notifications, and WebSocket live updates.
Full test suite (275 backend + 33 frontend tests), Docker Compose, CI/CD, and
docs (ADRs, data model, API, security, traceability, demo script).

## Backend deep dives

### Capacity & concurrency
- Every booking mutation locks the service row (`SELECT … FOR UPDATE`).
- A pure sweep line computes max overlap of active intervals including the new
  booking; rejects when it exceeds `service.capacity`.
- Tested with real threads/barriers: 1 capacity × 20 bookings, 3 capacity × 10,
  10-thread idempotency, confirm-vs-cancel, reopen-vs-create.

### State machine
- Five statuses: PENDING, CONFIRMED, IN_PROGRESS, COMPLETED, CANCELLED.
- PENDING is reachable only via admin `/reopen` (not direct status change).
- Every transition appends `BookingStatusHistory` and increments `version`.
- Full 5×5 matrix unit-tested for both customer and admin actors.

### Auth
- Access: short JWT (15 min), in-memory client-side.
- Refresh: opaque, argon2-hashed, HttpOnly SameSite cookie `sb_refresh`.
- Rotation on every use; replay revokes the whole family (`family_id`).
- Refresh/logout require `X-Requested-With: XMLHttpRequest` + allowed Origin
  (CSRF mitigation).
- Failed-logins table drives account lockout with `Retry-After`.

### Cache
- Key `svc:v{version}:{scope}:{route}:{sha1(sorted params)}`; TTL 60s/30s.
- `INCR svc:version` invalidates all keys atomically after mutations.
- `X-Cache: HIT|MISS|BYPASS`; fail-open when Redis is down.

### DB choices
- UUID IDs, `numeric(10,2)` money (serialized as decimal strings), enums as
  `varchar` + CHECK, `timestamptz` in Asia/Kathmandu.
- Delete only when no bookings; otherwise deactivate (`is_active=false`).

## Frontend deep dives

### Stack
- React 18 + Vite + strict TypeScript, Tailwind + Radix UI, TanStack Query,
- React Hook Form + Zod, Sonner toasts, Lucide icons.

### Auth flow
- Access token in memory; refresh via HttpOnly cookie + single-flight refresh
  promise (no replayed rotations).
- 401 → single-flight refresh → retry once → clear session + redirect to login.

### Data & filters
- All filterable lists sync to `URLSearchParams` (shareable/bookmarkable).
- Debounced search, `withFilters()` resets pagination on filter change.
- `keepPreviousData` placeholders; mutations invalidate `queryKeys.*`.

### UX
- Loading skeletons, error states with retry, empty states with actions.
- Skip-to-content link, `aria-*` labels, focus-visible rings, reduced-motion
  support, responsive sidebar/dialog.

## System design questions

Q: How do you prevent double-booking under concurrency?
A: Row lock per service + sweep line; DB serialises mutations per service.

Q: How does the client survive token expiry?
A: Single-flight refresh; concurrent 401s share one promise; one retry; then
logout.

Q: Why is cache invalidation just one `INCR`?
A: The version token is part of every key, so bumping it invalidates everything
atomically — no per-key tracking.

Q: What if WebSocket delivery fails?
A: Events are hints; the UI refetches from the API. Correctness never depends on
the socket.

Q: Delete vs deactivate?
A: Deactivate is always allowed and preserves history; delete is allowed only
when zero bookings reference the service.

## Honest gaps (this build)
- Docker Compose build/smoke not run (Docker engine unavailable in session).
- No real cloud deployment, screenshots, or production URLs.
- Frontend unit coverage is focused on libs/UI; page components are covered by
  typecheck + lint + build rather than extensive component tests.
