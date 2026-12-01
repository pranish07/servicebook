# ADR 0006 — Version-token cache with X-Cache and fail-open BYPASS

**Status:** Accepted  
**Date:** 2026-12-01

## Context
Listing/stats endpoints are read-heavy and should be cached, but cache invalidation
after booking mutations is hard to get right across many parameter combinations.

## Decision
- Key: `svc:v{version}:{scope}:{route}:{sha1(sorted params)}`
- TTL: 60s (listings), 30s (stats)
- Header: `X-Cache: HIT|MISS|BYPASS`
- Invalidation: `INCR svc:version` bumps the version token, invalidating every key
  atomically.
- Fail-open: if Redis is down, `X-Cache: BYPASS` and the request proceeds
  uncached.

## Consequences
+ Simple, correct invalidation (one INCR clears all keys).
+ Graceful degradation when Redis is unavailable.
- Writes pay one extra `INCR` per mutation; all reads pay a `GET`.
