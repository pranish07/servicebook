# ADR 0003 — PostgreSQL enum representation: varchar + CHECK

**Status:** Accepted  
**Date:** 2026-12-01

## Context
SQLAlchemy 2.0 `Enum` types can create native PostgreSQL `enum` types, which are
hard to alter (adding a value requires a rewrite lock in older PG) and awkward
with Alembic.

## Decision
Booking status, user role, and similar enums are stored as `varchar` with a
`CHECK` constraint listing allowed values. Pydantic validates on input.

## Consequences
+ Easy Alembic migrations; trivial to add statuses; portable across DBs.
- DB does not reject misspellings outside CHECK (but CHECK does).
- Application must treat strings as closed sets (done via `BookingStatus` type).
