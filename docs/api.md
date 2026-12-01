# API specification

Base path: `/api/v1`. All JSON errors use the envelope:

```json
{
  "error": {
    "code": "CODE",
    "message": "Human-readable message",
    "details": null,
    "request_id": "req-..."
  }
}
```

Responses include `X-Request-ID`. Cached responses include `X-Cache: HIT|MISS|BYPASS`.

## Auth

### POST /auth/register
Body: `RegisterRequest` (email, full_name, phone?, password ≥10).
Always creates a CUSTOMER. Sets `sb_refresh` cookie. Returns `TokenResponse`.
Rate-limited: 5/hr per IP.

### POST /auth/login
Body: `LoginRequest` (email, password). Sets refresh cookie. Returns token.
Rate-limited: 10/min per IP. Locks account after repeated failures.

### POST /auth refresh
Requires `sb_refresh` cookie, `X-Requested-With: XMLHttpRequest`, allowed Origin.
Rotates the refresh token; replay revokes the family. Rate-limited 30/min.

### POST /auth/logout
Same browser-request requirements. Revokes token, clears cookie. 204.

### GET /auth/me
Bearer access token. Returns current `UserOut`.

## Services

### GET /services
Query: `q`, `category`, `min_price`, `max_price`, `is_active` (admin), `sort_by`,
`sort_order`, `page`, `page_size`. Cached 60s per role scope. `X-Cache` header.
Returns `Page[ServiceOut]`.

### GET /services/categories
Cached list of distinct categories.

### GET /services/{service_id}
Customers get 404 for inactive services. Cached.

### GET /services/{service_id}/availability
Query `date` (ISO). Never cached. Returns `AvailabilityOut` with slots marked
PAST/LEAD_TIME/FULL/CLOSED_DAY or available with `remaining`.

### POST /services (admin)
Creates a service. Name/price changes never rewrite existing booking snapshots.

### PATCH /services/{service_id} (admin)

### DELETE /services/{service_id} (admin)
409 if the service has any bookings.

## Bookings (customer)

### POST /bookings
Body: `BookingCreate` (service_id, scheduled_start with UTC offset,
contact_name, contact_phone, service_address?, notes?). Header
`Idempotency-Key` optional. Creates PENDING booking. Capacity enforced with
`FOR UPDATE` + sweep line. Idempotent replay returns 200 + `Idempotent-Replay:
true`.

### GET /bookings
Filters: `status` (repeatable), `date_from`, `date_to`, `service_id`, sort,
pagination. Business-timezone date range.

### GET /bookings/summary
Counts by status + next 3 upcoming.

### GET /bookings/{booking_id}
ETag = version; `If-None-Match` → 304.

### POST /bookings/{booking_id}/cancel
Body: optional reason. PENDING anytime before start; CONFIRMED when
`start - now >= window` (boundary allowed). Other statuses rejected first by
state machine.

## Admin bookings

### GET /admin/bookings
All bookings, filters incl. `customer_id`, `q` over reference/customer name/email.

### GET /admin/bookings/{booking_id}

### PATCH /admin/bookings/{booking_id}/status
Body: `StatusUpdateRequest` (status, reason?, expected_version?). Legal
transitions only. Cancellation needs reason ≥10 chars. PENDING unreachable
directly (use /reopen). Optimistic concurrency via expected_version → 409
`VERSION_CONFLICT`.

### POST /admin/bookings/{booking_id}/reopen
Body: `ReopenRequest` (reason 10–500 chars). From CANCELLED only; start future;
service active; capacity re-checked under lock.

### GET /admin/stats
Counts by status, today, next 7 days, 30-day completed revenue, 14-day series,
top services. Cached 30s, `X-Cache`.

## Users (admin)

### GET /users
`q`, `role`, `is_active`, sort, pagination. Never-logged-in users sort last.

## Notifications

### GET /notifications
`unread_only`, pagination.

### GET /notifications/unread-count

### POST /notifications/{id}/read

### POST /notifications/read-all

## Realtime

### WS /api/v1/ws
First message must be `{type: "auth", token}`. Server sends `{type: "ready"}`,
then best-effort events: `booking.created`, `booking.updated`,
`notification.created`, `ping`/`pong`. Max 5 sockets per user.

## Ops

### GET /health → `{"status":"ok","version":"..."}`
### GET /ready → DB + Redis status (503 if DB down)
### GET /metrics → Prometheus, `X-Metrics-Token`

## Schemas (selected)

- `ServiceOut`, `ServiceCreate`, `ServiceUpdate`
- `BookingOut`, `BookingDetailOut` (with history), `AdminBookingOut` (with
  customer), `BookingSummaryOut`
- `AdminStatsOut`, `AvailabilityOut`, `AvailabilitySlotOut`
- `UserOut`, `TokenResponse`, `NotificationOut`
- `Page[T]`: `{items, total, page, page_size, pages}`

## Money serialization

All monetary values (`price`, `completed_revenue_30d`, `price_snapshot`) are
`numeric(10,2)` in PostgreSQL and serialized as decimal strings (e.g.
`"2500.00"`, `"1250.50"`) in JSON. The frontend parses them with `Number()`.

## Timezone

All `scheduled_start` / `scheduled_end` / `created_at` timestamps are
`timestamptz` serialized as ISO-8601 with an offset (e.g.
`2026-12-10T10:00:00+05:45`). The frontend renders everything in Asia/Kathmandu.
