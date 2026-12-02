# ER Diagram

Mermaid diagram of the ServiceBook PostgreSQL schema.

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