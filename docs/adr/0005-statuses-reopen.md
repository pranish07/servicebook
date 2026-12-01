# ADR 0005 — Booking statuses & explicit reopen flow

**Status:** Accepted  
**Date:** 2026-12-01

## Context
Bookings progress through a lifecycle. Customers should not be able to resurrect
cancelled bookings directly; only administrators can reopen, and only when the
slot is still available.

## Decision
Five statuses: PENDING, CONFIRMED, IN_PROGRESS, COMPLETED, CANCELLED.
- PENDING is reachable only through the admin `/reopen` endpoint (not via direct
  status change).
- Reopen requires: CANCELLED status, future start, active service, capacity free
  (locked check), and a 10–500 character reason.
- Every transition appends a `BookingStatusHistory` row and increments `version`.

## Consequences
+ Clear audit trail; customers cannot bypass the state machine.
+ Admin override is explicit and reason-documented.
- Reopen adds an extra round-trip for customers who cancelled by mistake.

## Related
State machine unit tests (5×5 matrix).
