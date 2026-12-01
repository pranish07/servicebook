# ADR 0008 — Events are hints; correctness never depends on WebSocket delivery

**Status:** Accepted  
**Date:** 2026-12-01

## Context
We wanted live booking updates, but WebSockets can drop, reconnect, or be
blocked. The UI must remain correct without them.

## Decision
- WebSocket `/api/v1/ws` with first-message JWT auth, Redis pub/sub bridge
  across containers.
- Services publish `booking.*` / `notification.created` events best-effort after
  commit.
- The frontend treats events as cache-invalidations hints (TanStack Query
  refetch), never as the source of truth.

## Consequences
+ UX feels real-time when the socket is up; fully correct when it is down.
+ No complex exactly-once or replay logic on the client.

## Related
`app/realtime/hub.py`, `app/realtime/router.py`, `frontend/src/realtime/`.
