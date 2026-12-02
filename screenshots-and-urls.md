# Screenshots and Live URLs

## Live Deployment URLs

- **Frontend (Vercel):** https://servicebook-sooty.vercel.app
- **Backend API (Render):** https://servicebook-api-vqr1.onrender.com

## Admin Page

**URL:** https://servicebook-sooty.vercel.app/admin

**Login required:** Use the demo admin credentials.

**Credentials:**
- Email: `admin@servicebook.app`
- Password: `adminService`

**Expected UI:**

Upon successful login, the Admin Dashboard displays:

- **StatCards** showing live totals: total bookings, today's bookings, next 7 days, 30-day completed revenue.
- **Recent bookings list** with status badges (PENDING/CONFIRMED/IN_PROGRESS/COMPLETED/CANCELLED).
- **Top services** chart by booking count.
- **Booking timeline** (bookings-per-day).
- **Navigation sidebar** with links:
  - Dashboard
  - Booking Management
  - Service Management
  - User Management
  - Logout

**Key actions visible:**

- **Filter bookings** by status (PENDING/CONFIRMED/IN_PROGRESS/COMPLETED/CANCELLED), date range, and search query (reference/customer name/email).
- **Update booking status** via PATCH `/admin/bookings/{id}/status` — legal transitions only (PENDING→CONFIRMED, CONFIRMED→IN_PROGRESS, IN_PROGRESS→COMPLETED, plus cancels). Optimistic concurrency via `expected_version` → 409 on version conflict.
- **Reopen booking** from CANCELLED only via `POST /admin/bookings/{id}/reopen` with reason (10–500 chars), re-checking service active/capacity under lock.
- **Deactivate/activate service** via toggle — only never-booked services can be hard-deleted; otherwise deactivate preserves bookings and snapshots.
- **Create service** via modal form — name, description, category, price, duration, slot interval, capacity, opening/closing hours, available weekdays.
- **User management** — list all users with role, email, last login, and ability to change roles or soft-deactivate.

**Verification (done during setup):**

- `POST /admin/login` with admin credentials → 200, refresh cookie set on Vercel domain.
- `GET /admin/bookings` → 200, returns paginated list of all bookings with filters.
- `PATCH /admin/bookings/{id}/status` with valid transition → 200, updates status and records history.
- Login screen shows **Demo accounts** card with both admin and customer accounts click-to-fill.

## Customer Page

**URL:** https://servicebook-sooty.vercel.app/

**Login required** (or browse publicly for service listing).

**Credentials (to login as customer):**
- Email: `customer@servicebook.app`
- Password: `CustomerService`

**Expected UI (unauthenticated view):**

- **Hero section** with value proposition and call-to-action.
- **Service listing grid** — cards showing service name, category, price, duration, and "Book" call-to-action.
- **Filters** by category, price range, and availability.
- **Search bar** to search services by name.

**After login as customer:**

- **Dashboard/My Bookings** section showing:
  - Booking counts by status (PENDING/CONFIRMED/IN_PROGRESS/COMPLETED/CANCELLED).
  - **Upcoming appointments** list with service name, date, time, and status badge.
  - **Action buttons** for eligible bookings: Cancel (PENDING anytime; CONFIRMED within window).
- **Service detail page** — shows description, price, duration, availability calendar with slots, and "Book" button.
- **Booking creation form** — select date, time slot, provide contact name/phone/address (optional), notes. Includes idempotency key input (optional). On success: toast confirmation, reference number (e.g., SB-20261210-A1B2), and navigation to booking detail.
- **Login/Register links** in the header.

**Verification (done during setup):**

- `POST /customer/login` with customer credentials → 200, refresh cookie set on Vercel domain.
- `GET /services` → 200, returns paginated list of active services with filters.
- `POST /bookings` with valid payload → 200, creates PENDING booking, capacity enforced.
- `POST /api/v1/auth/refresh` with refresh cookie → 200, new access token.
- WebSocket `wss://servicebook-api-vqr1.onrender.com/api/v1/ws` with `Origin: https://servicebook-sooty.vercel.app` → opens, sends auth token, receives `{"type":"ready"}`.

## Notes

- The frontend uses **TanStack Query** for data fetching, **React Hook Form + Zod** for validation, and **Tailwind CSS + Radix UI** for components.
- Protected routes: `/admin/*` require `roles={["ADMIN"]}`; all other routes are public but show login prompt for booking actions.
- Refresh cookies are `HttpOnly; SameSite=lax; Secure`; they are set on the Vercel domain and sent to Render API via the `vercel.json` `/api/*` proxy.
- WebSocket connections are **not proxied** by Vercel rewrites; the browser must connect directly to the Render URL (`VITE_WS_BASE_URL=https://servicebook-api-vqr1.onrender.com`).