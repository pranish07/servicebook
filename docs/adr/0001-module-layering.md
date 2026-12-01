# ADR 0001 — Strict module layering (router → service → repository → models)

**Status:** Accepted  
**Date:** 2026-12-01  
**Author:** ServiceBook engineering

## Context
The backend needed to be maintainable and testable. Early prototypes mixed SQL,
business rules, and HTTP handling in single files, making it hard to reason
about transactions and to unit-test rules without a DB.

## Decision
Every module is split into `router.py`, `schemas.py`, `service.py`,
`repository.py`, `models.py`. Routers parse and marshal only; services own
business rules; repositories own SQL; models own the schema. Pure modules
(`state_machine.py`, `capacity.py`, `policy.py`, `availability.py`) contain zero
framework or DB code. `.importlinter` contracts document the intent.

## Consequences
+ Easy to unit-test services and policy without a database.
+ Clear ownership; reviewers know where a rule lives.
- More files per feature; slightly more boilerplate.

## Related
ADR 0004 (DB-enforced capacity), ADR 0006 (versioned cache).
