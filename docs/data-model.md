# Data model

ServiceBook uses PostgreSQL 16 with SQLAlchemy 2.0 (sync). All IDs are UUIDs.
Money is `numeric(10,2)` and serialized as decimal strings in JSON. Enums are
`varchar` with a `CHECK` constraint. The business timezone is `Asia/Kathmandu`.

## Tables

### users
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | gen_random_uuid() |
| email | varchar, unique, not null | EmailStr, lowercase-normalised |
| full_name | varchar(200), not null | |
| phone | varchar(32) | optional |
| password_hash | text, not null | argon2 |
| role | varchar, CHECK(CUSTOMER/ADMIN), default CUSTOMER | uppercase |
| is_active | boolean, default true | soft deactivation |
| last_login_at | timestamptz | |
| created_at | timestamptz, default now() | |

### services
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| name | varchar(200), not null | |
| description | text, not null | |
| category | varchar(80), not null | |
| price | numeric(10,2), not null, >= 0 | |
| duration_minutes | int, 5–1440 | |
| slot_interval_minutes | int, 5–1440 | |
| capacity | int, 1–1000 | concurrent bookings |
| opening_time | time | Asia/Kathmandu wall time |
| closing_time | time | |
| available_weekdays | int[] | ISO 1–7 |
| is_active | boolean, default true | deactivation ≠ deletion |
| created_at / updated_at | timestamptz | |

### bookings
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| reference | varchar, unique | e.g. SB-20261210-A1B2 |
| service_id | UUID FK services | |
| customer_id | UUID FK users | |
| status | varchar, CHECK(5 statuses) | PENDING/CONFIRMED/IN_PROGRESS/COMPLETED/CANCELLED |
| service_name_snapshot | varchar(200) | frozen at booking time |
| price_snapshot | numeric(10,2) | frozen at booking time |
| scheduled_start | timestamptz | Asia/Kathmandu |
| scheduled_end | timestamptz | start + duration |
| contact_name | varchar(200) | |
| contact_phone | varchar(32) | |
| service_address | varchar(500) | optional |
| notes | varchar(2000) | optional |
| version | int, default 1 | optimistic concurrency |
| cancelled_at | timestamptz | |
| cancelled_by_id | UUID FK users | |
| cancellation_reason | varchar(500) | |
| created_at / updated_at | timestamptz | |

Indexes: `uq_bookings_reference`, `uq_bookings_customer_idempotency`,
`ix_bookings_service_start_end` (capacity queries),
`ix_bookings_customer_status`, `ix_bookings_status_start`.

### booking_status_history
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| booking_id | UUID FK bookings | |
| from_status | varchar | NULL for creation |
| to_status | varchar | |
| action | varchar | e.g. CREATED_BY_CUSTOMER, CONFIRMED_BY_ADMIN |
| changed_by_id | UUID FK users | |
| reason | varchar(500) | |
| created_at | timestamptz | |

### notifications
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| user_id | UUID FK users | |
| booking_id | UUID FK bookings | optional |
| type | varchar | e.g. booking_confirmed |
| title | varchar(200) | |
| body | text | |
| data | jsonb | |
| is_read | boolean, default false | |
| read_at | timestamptz | |
| created_at | timestamptz | |

### email_outbox
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| notification_id | UUID FK notifications | |
| to_email | varchar | |
| subject | varchar(200) | |
| body | text | |
| status | varchar | pending/sent/failed |
| attempts | int | |
| last_error | text | |
| created_at / updated_at | timestamptz | |

### refresh_tokens
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| user_id | UUID FK users | |
| token_hash | text | argon2 |
| family_id | UUID | rotation family |
| revoked | boolean | |
| revoked_at | timestamptz | |
| expires_at | timestamptz | |
| created_at | timestamptz | |

### failed_logins
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| email | varchar | |
| ip_address | varchar | |
| attempted_at | timestamptz | |

## Constraints & rules enforced in DB

- `CHECK` on booking status (5 values), user role (2 values).
- `CHECK` price >= 0, capacity 1–1000, duration 5–1440.
- Unique reference; unique customer+idempotency key.
- `FOREIGN KEY` with `ON DELETE RESTRICT` so referenced services/users cannot be
  deleted while bookings exist.
- Service `closing_time > opening_time` enforced in Pydantic (and documented for
  DB triggers if added later).

### ER Diagram (Mermaid)

```mermaid
erDiagram
    users {
        id UUID PK
        email VARCHAR "unique, not null"
        full_name VARCHAR "not null"
        phone VARCHAR
        password_hash TEXT "not null"
        role VARCHAR "CHECK(CUSTOMER/ADMIN), default CUSTOMER"
        is_active BOOLEAN "default true"
        last_login_at TIMESTAMPTZ
        created_at TIMESTAMPTZ
    }
    services {
        id UUID PK
        name VARCHAR "not null"
        description TEXT "not null"
        category VARCHAR "not null"
        price NUMERIC "not null, >= 0"
        duration_minutes INT "5-1440"
        slot_interval_minutes INT "5-1440"
        capacity INT "1-1000"
        opening_time TIME
        closing_time TIME
        available_weekdays INT[]
        is_active BOOLEAN "default true"
        created_at TIMESTAMPTZ
    }
    bookings {
        id UUID PK
        reference VARCHAR "unique, e.g. SB-20261210-A1B2"
        service_id UUID "FK services"
        customer_id UUID "FK users"
        status VARCHAR "CHECK(5 statuses)"
        service_name_snapshot VARCHAR "frozen at booking time"
        price_snapshot NUMERIC "frozen at booking time"
        scheduled_start TIMESTAMPTZ "Asia/Kathmandu"
        scheduled_end TIMESTAMPTZ
        contact_name VARCHAR
        contact_phone VARCHAR
        service_address VARCHAR "optional"
        notes VARCHAR "optional"
        version INT "default 1"
        cancelled_at TIMESTAMPTZ
        cancelled_by_id UUID "FK users"
        cancellation_reason VARCHAR "optional"
        created_at TIMESTAMPTZ
    }
    booking_status_history {
        id UUID PK
        booking_id UUID "FK bookings"
        from_status VARCHAR
        to_status VARCHAR
        action VARCHAR
        changed_by_id UUID "FK users"
        reason VARCHAR "500"
        created_at TIMESTAMPTZ
    }
    notifications {
        id UUID PK
        user_id UUID "FK users"
        booking_id UUID "FK bookings" optional
        type VARCHAR
        title VARCHAR "200"
        body TEXT
        data JSONB
        is_read BOOLEAN "default false"
        read_at TIMESTAMPTZ
        created_at TIMESTAMPTZ
    }
    refresh_tokens {
        id UUID PK
        user_id UUID "FK users"
        token_hash TEXT
        family_id UUID "rotation family"
        revoked BOOLEAN
        revoked_at TIMESTAMPTZ
        expires_at TIMESTAMPTZ
        created_at TIMESTAMPTZ
    }
    failed_logins {
        id UUID PK
        email VARCHAR
        ip_address VARCHAR
        attempted_at TIMESTAMPTZ
    }
```
```
## Delete vs deactivate

- **Deactivate** (`is_active = false`): always allowed; service hidden from
  customers, bookings and snapshots preserved.
- **Delete**: only allowed when `COUNT(bookings) = 0` for the service; else 409.
