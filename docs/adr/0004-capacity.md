# ADR 0004 — Capacity enforcement: per-service FOR UPDATE + sweep line

**Status:** Accepted  
**Date:** 2026-12-01

## Context
Multiple customers can book the same service slot concurrently. We needed a
concurrency-safe capacity check without serialising all bookings globally.

## Decision
- Every booking mutation takes `SELECT ... FOR UPDATE` on the service row
  (serialises per service).
- The peak-concurrency sweep line (`capacity.py`) computes the maximum overlap
  of active intervals including the new booking and rejects when it exceeds
  `service.capacity`.
- Cancellation frees capacity immediately (status change to CANCELLED).
- Admin reopen re-checks capacity under the same lock.

## Consequences
+ Correct under real threads/barriers (tested 1×20, 3×10).
+ No lost updates; the DB row lock is the source of truth.
- Contention on a popular service serialises mutations (acceptable for the
  expected volume).

## Related
Concurrency tests in `tests/concurrency/`.
