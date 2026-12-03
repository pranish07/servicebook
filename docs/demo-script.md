# Demo script

Demo video:

- Part 1: https://drive.google.com/file/d/1RiJ4MjgpYHU2RxmapQPD6_BkrrT8VG12/view?usp=sharing
- Part 2: https://drive.google.com/file/d/1b-VMK4LNiPaEUohf91jioIEhfcP0iDqb/view?usp=sharing

ServiceBook live demo: about 12 minutes. Use the live URLs below; the demo
accounts are also shown on the login page.

- Frontend: https://servicebook-sooty.vercel.app
- API: https://servicebook-api-vqr1.onrender.com
- Swagger: https://servicebook-api-vqr1.onrender.com/docs
- Health: https://servicebook-api-vqr1.onrender.com/ready

Demo accounts (demo data, for review only):

- Admin: `admin@servicebook.app` / `adminService`
- Customer: `customer@servicebook.app` / `CustomerService`

## 0–2 min · Open and sign in as customer

1. Open https://servicebook-api-vqr1.onrender.com/ready first to wake the free
   Render instance, then open https://servicebook-sooty.vercel.app.
2. Sign in as customer (`customer@servicebook.app` / `CustomerService`).
3. Observe: the customer lands on the dashboard: bookings by status (Pending,
   Confirmed, In progress, Completed, Cancelled) and the next appointments.

## 2–5 min · Browse services and book

_Click Browse services in the menu._

1. Use search, category, and price filters.
2. Open a service (for example Deep Home Cleaning). Note duration, capacity,
   opening hours (Asia/Kathmandu).
3. Pick a date and an available slot. The "left" count decrements as others
   book.
4. Fill contact name/phone/address/notes, click "Request booking".
5. Observe: the booking is created as **PENDING**, reference `BK-…`, a toast
   confirms, and it appears in "My bookings".

## 5–7 min · Sign in as admin and manage the queue

1. Sign out, sign in as admin (`admin@servicebook.app` / `adminService`).
2. Dashboard: open orders, today, next 7 days, 30-day revenue, bookings-per-day
   chart, top services.
3. Open "Bookings", find the customer's PENDING booking.
4. Open the booking detail. Move it PENDING → CONFIRMED ("Confirm booking").
5. Observe: status history records the transition with admin id and time.

## 7–9 min · Lifecycle and cancellation

1. Advance the booking: CONFIRMED → IN_PROGRESS → COMPLETED.
2. Open a different CONFIRMED booking; click "Cancel booking", enter a reason
   (at least 10 characters for admin).
3. Observe: status → CANCELLED, cancellation reason recorded, customer notified
   (the notifications inbox shows the update).

## 9–10 min · Reopen (admin only)

1. Open the cancelled booking. Click "Reopen booking", enter a reason.
2. Observe: status → PENDING, capacity re-checked, history records the reopen.
   Try reopen on a booking whose start has passed → 409.

## 10–11 min · Realtime and cache

1. Open two browsers side by side (customer and admin).
2. Admin confirms a customer PENDING booking; the customer's "My bookings"
   updates over the WebSocket (status badge changes).
3. Hit https://servicebook-api-vqr1.onrender.com/ready and `/health`; check
   `X-Cache: HIT`/`MISS` on a listing response.

## 11–12 min · Ops and security notes

1. Show https://servicebook-api-vqr1.onrender.com/docs (OpenAPI) and `/ready`.
2. Point out: HttpOnly refresh cookie (not readable by JavaScript), short access
   token, `X-Request-ID` on responses, `X-Content-Type-Options: nosniff` and
   `Cache-Control: no-store` from the API, and the production config validator
   (rejects weak secrets, wildcard CORS and demo passwords).

## Success criteria

- Customer can book an available slot; the booking starts PENDING.
- Admin can confirm/start/complete/cancel/reopen with reasons.
- Cancelled bookings cannot be reopened after their start time.
- Real-time updates flow between admin and customer browsers.
- `/ready` returns 200 with database ok.

## Appendix A · Do not say

- Do not claim load, chaos or browser end-to-end testing.
- Do not claim `docker compose up` runs in CI; CI checks compose syntax only.
- Do not claim email verification or password reset exists.
- Do not show tokens, cookies, database URLs or cloud secrets on screen.

## Appendix B · If something goes wrong

- First request is slow: wait for `/ready` to return 200, then reload the
  frontend. Free Render instances sleep when idle.
- Live updates stop: the WebSocket reconnects automatically; refresh the page
  if it does not. The UI remains correct without realtime events.
- Slot is full: choose another date or slot; capacity is enforced per service.
- Login is locked: repeated failures lock the account for 15 minutes. Use the
  other demo account instead of retrying.

## Known limitations (demo)

- Docker Compose runtime is not exercised in CI; only compose syntax is checked.
- No browser end-to-end tests.
- Demo passwords are simple; change them after review.
