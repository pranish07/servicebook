# ER Diagram

Mermaid diagram of the ServiceBook PostgreSQL schema. It mirrors the SQLAlchemy
models and `backend/alembic/versions/0001_initial.py`.

```mermaid
erDiagram
    users {
        uuid id PK
        varchar_320 email
        varchar_200 full_name
        varchar_32 phone
        varchar_255 password_hash
        varchar_16 role
        boolean is_active
        int failed_login_attempts
        timestamptz locked_until
        timestamptz last_login_at
        timestamptz created_at
        timestamptz updated_at
    }
    services {
        uuid id PK
        varchar_200 name
        text description
        varchar_80 category
        numeric_10_2 price
        int duration_minutes
        int slot_interval_minutes
        int capacity
        time opening_time
        time closing_time
        smallint_array available_weekdays
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    bookings {
        uuid id PK
        varchar_11 reference UK
        uuid customer_id FK
        uuid service_id FK
        varchar_16 status
        timestamptz scheduled_start
        timestamptz scheduled_end
        varchar_200 service_name_snapshot
        numeric_10_2 price_snapshot
        varchar_200 contact_name
        varchar_32 contact_phone
        varchar_500 service_address
        text notes
        varchar_64 idempotency_key
        varchar_64 idempotency_fingerprint
        timestamptz cancelled_at
        uuid cancelled_by_id FK
        text cancellation_reason
        int version
        timestamptz created_at
        timestamptz updated_at
    }
    booking_status_history {
        uuid id PK
        uuid booking_id FK
        varchar_16 from_status
        varchar_16 to_status
        varchar_32 action
        uuid changed_by_id FK
        text reason
        timestamptz created_at
        timestamptz updated_at
    }
    refresh_tokens {
        uuid id PK
        uuid user_id FK
        uuid family_id
        varchar_64 token_hash UK
        timestamptz expires_at
        timestamptz revoked_at
        uuid replaced_by_id FK
        text user_agent
        varchar_64 ip_address
        timestamptz created_at
        timestamptz updated_at
    }
    notifications {
        uuid id PK
        uuid user_id FK
        uuid booking_id FK
        varchar_48 type
        varchar_200 title
        text body
        jsonb data
        boolean is_read
        timestamptz read_at
        varchar_16 email_status
        int email_attempts
        timestamptz next_attempt_at
        text email_last_error
        timestamptz created_at
        timestamptz updated_at
    }

    users ||--o{ bookings : "customer"
    users |o--o{ bookings : "cancels"
    services ||--o{ bookings : "service"
    bookings ||--o{ booking_status_history : "history"
    users |o--o{ booking_status_history : "changed by"
    users ||--o{ refresh_tokens : "owns"
    refresh_tokens |o--o{ refresh_tokens : "replaced by"
    users ||--o{ notifications : "receives"
    bookings |o--o{ notifications : "relates to"
```

All tables use `UUIDPrimaryKeyMixin` (`id` with `gen_random_uuid()`) and
`TimestampMixin` (`created_at` and `updated_at`, both `timestamptz NOT NULL`,
default `now()`).

Email delivery is not a separate table: `notifications` carries `email_status`,
`email_attempts`, `next_attempt_at` and `email_last_error`. Failed-login state is
stored on `users` (`failed_login_attempts` and `locked_until`), not in a separate
`failed_logins` table.

See [data-model.md](data-model.md) for column lengths, defaults, CHECK
constraints and indexes.
