# Timed demo script

ServiceBook live demo: ~12 minutes. Assumes a fresh local stack with the demo
seed loaded (admin + customer accounts + 8 services + sample bookings).

Demo accounts (dev seed):
- Admin: `admin@servicebook.app` / `adminService`
- Customer: `customer@servicebook.app` / `CustomerService`

## 0–2 min · Open & sign in as customer

1. Open `http://localhost:5173` (or `http://localhost:8080` via nginx).
2. Sign in as customer (`customer@servicebook.app` / `CustomerService`).
3. Observe: "My bookings" landing shows your upcoming appointments and status
   counts (Pending/Confirmed/Completed/Cancelled).

## 2–5 min · Browse services & book

1. Go to "Browse services". Use search, category, and price filters.
2. Open a service (e.g. Deep Home Cleaning). Note duration, capacity, opening
   hours (Asia/Kathmandu).
3. Pick a date and an available slot. The "left" count decrements as others
   book (open a second browser to race if you want).
4. Fill contact name/phone/address/notes, click "Request booking".
5. Observe: booking created as **PENDING**, reference `SB-…`, toast confirms,
   and it appears in "My bookings".

## 5–7 min · Sign in as admin & manage the queue

1. Sign out, sign in as admin (`admin@servicebook.app` / `adminService`).
2. Dashboard: open orders, today, next 7 days, 30-day revenue, bookings-per-day
   chart, top services.
3. Open "Booking queue", find the customer's PENDING booking.
4. Open the booking detail. Move it PENDING → CONFIRMED ("Confirm booking").
5. Observe: status history records `CONFIRMED_BY_ADMIN` with admin id and time.

## 7–9 min · Lifecycle & cancellation

1. Advance the booking: CONFIRMED → IN_PROGRESS → COMPLETED.
2. Open a different CONFIRMED booking; click "Cancel booking", enter a reason
   (≥10 chars for admin).
3. Observe: status → CANCELLED, cancellation reason recorded, customer notified
   (notifications inbox shows the update).

## 9–10 min · Reopen (admin only)

1. Open the cancelled booking. Click "Reopen booking", enter a reason.
2. Observe: status → PENDING, capacity re-checked, history records
   `REOPENED_BY_ADMIN`. Try reopen on a booking whose start has passed → 409.

## 10–11 min · Realtime & cache

1. Open two browsers side by side (customer + admin).
2. Admin confirms a customer PENDING booking; customer's "My bookings" updates
   via the WebSocket (status badge changes).
3. Hit `http://localhost:8000/ready` and `/health`; check `X-Cache: HIT`/`MISS`
   on a listing response.

## 11–12 min · Ops & security notes

1. Show `/docs` (OpenAPI) and `/ready`.
2. Point out: HttpOnly refresh cookie (not readable by JS), short access token,
   `X-Request-ID` on responses, `X-Frame-Options: DENY`, production config
   validator (rejects weak secrets/wildcard CORS/demo passwords).

## Success criteria
- Customer can book an available slot; the booking starts PENDING.
- Admin can confirm/start/complete/cancel/reopen with reasons.
- Cancelled bookings cannot be reopened after their start time.
- Real-time updates flow between admin and customer browsers.
- `/ready` returns 200 with database ok.

## Known limitations (demo)
- Demo passwords are intentionally simple; change them in production.
- Docker Compose smoke was not run in this session (engine unavailable).
- No production URLs or real screenshots are available.
