# ER Diagram

Mermaid diagram of the ServiceBook PostgreSQL schema.

```mermaid
erDiagram
    users {
        id UUID PK
        email VARCHAR
        full_name VARCHAR
        phone VARCHAR
        password_hash TEXT
        role VARCHAR
        is_active BOOLEAN
        last_login_at TIMESTAMPTZ
        created_at TIMESTAMPTZ
    }
    services {
        id UUID PK
        name VARCHAR
        description TEXT
        category VARCHAR
        price NUMERIC
        duration_minutes INT
        slot_interval_minutes INT
        capacity INT
        opening_time TIME
        closing_time TIME
        available_weekdays INT[]
        is_active BOOLEAN
        created_at TIMESTAMPTZ
    }
    bookings {
        id UUID PK
        reference VARCHAR
        service_id UUID
        customer_id UUID
        status VARCHAR
        service_name_snapshot VARCHAR
        price_snapshot NUMERIC
        scheduled_start TIMESTAMPTZ
        scheduled_end TIMESTAMPTZ
        contact_name VARCHAR
        contact_phone VARCHAR
        service_address VARCHAR
        notes VARCHAR
        version INT
        cancelled_at TIMESTAMPTZ
        cancelled_by_id UUID
        cancellation_reason VARCHAR
        created_at TIMESTAMPTZ
    }
    booking_status_history {
        id UUID PK
        booking_id UUID
        from_status VARCHAR
        to_status VARCHAR
        action VARCHAR
        changed_by_id UUID
        reason VARCHAR
        created_at TIMESTAMPTZ
    }
    notifications {
        id UUID PK
        user_id UUID
        booking_id UUID
        type VARCHAR
        title VARCHAR
        body TEXT
        data JSONB
        is_read BOOLEAN
        read_at TIMESTAMPTZ
        created_at TIMESTAMPTZ
    }
    refresh_tokens {
        id UUID PK
        user_id UUID
        token_hash TEXT
        family_id UUID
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