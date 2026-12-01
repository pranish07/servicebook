# ADR 0007 — React Query single-flight refresh + URL-synced filters

**Status:** Accepted  
**Date:** 2026-12-01

## Context
The frontend must survive access-token expiry (401) without replaying rotating
refresh tokens, and list pages must be shareable/bookmarkable via the URL.

## Decision
- `refreshSession()` is single-flight: concurrent 401s share one refresh promise.
- Filters live in `URLSearchParams`; a `withFilters()` helper sets/deletes params
  and resets pagination. A debounced search avoids chatty queries.
- TanStack Query caches pages with `keepPreviousData`; mutations invalidate
  `queryKeys.bookings.all` / `admin.all`.

## Consequences
+ No replayed refresh tokens; bookmarkable filtered lists.
+ Optimistic-feeling navigation with stable placeholders.
- Filter state is URL-only (no localStorage persistence).
