# Requirements — CineTicket (cinema-ticket)

Version 1.1 — 2026-12-24 — Status: revised after Gate 1 review (hero requirement only; MVP scope unchanged); awaiting Gate 1 approval.
Research basis: `docs/cinema-ticket/research-notes.md` (CinemaTicket.org observed; Vazirmatn npm verified; seat-map details are reasoned, not sourced).

## Goal
A Persian (fa-IR), right-to-left cinema ticket booking website with a dark cinematic look and an
interactive Blender-built 3D hero (GLB rendered with WebGL via React Three Fiber, still-image
fallback). A visitor can browse fictional movies and showtimes, choose seats on an interactive
seat map, hold them for 10 minutes, pay through a simulated gateway, and receive a booking with a
unique ticket code. The hard guarantee is that no seat is ever confirmed twice for the same
showtime, even under concurrent requests.

## Users and scale
- **Guest visitor**: browses movies, details, showtimes, and the seat map; cannot hold or book.
- **Registered user**: registers/logs in, holds seats, pays (simulated), views "My tickets".
- **Scale (MVP, single cinema, single server)**: ~6 fictional movies, 3 days of showtimes, one
  hall of 8 rows x 10 seats (80 seats). Target: 50 concurrent browsers, 10 simultaneous booking
  attempts for the same seat with exactly one winner. SQLite is sufficient; correctness over
  throughput.
- **Money/data sensitivity**: no real money (simulated payment), no real personal data beyond a
  display name and email/password. All movies, posters, and showtimes are fictional.

## Domain rules (fixed decisions)
- **R1 Hold TTL**: a seat hold expires 600 seconds (10 min) after creation. Expired holds no
  longer block seats; the seats are available again.
- **R2 Max seats**: at most 6 seats per booking (enforced on hold creation and on payment).
- **R3 Seat layout**: rows 1–8, seats 1–10 per row, seat label `R{row}-S{seat}` (e.g. `R3-S7`).
  Rows 1–6 are **standard** (120,000 Toman); rows 7–8 are **VIP** (180,000 Toman).
- **R4 Pricing**: total = sum of server-side seat prices. Prices from the client are never trusted.
  All prices are shown with "تومان" in Persian digits.
- **R5 Double-booking invariant**: for any (showtime, seat) pair there is at most one confirmed
  booking, enforced by a database unique constraint, not only by application checks.
- **R6 Payment failure**: a failed simulated payment releases all holds of that attempt
  immediately; those seats return to "available" at once and no ticket code is issued.
- **R7 Accounts**: guests may browse; holding seats and paying require login. Booking endpoints
  require an authenticated session.

## User stories + acceptance criteria
- [ ] **US-1 Browse movies (guest)** — As a visitor, I want to see the list of movies, so that I can choose one.
  - AC-01: Home page lists all seeded movies as cards showing poster, Persian title, genre, duration in minutes, and rating out of 5.
  - AC-02: All visible text is Persian and the page is RTL (`<html lang="fa" dir="rtl">`).
  - AC-03: Clicking a card opens that movie's detail page; an unknown movie id shows a Persian "not found" state, not a crash.
  - AC-04: If there are no movies, a Persian empty state is shown.
- [ ] **US-2 Movie detail** — As a visitor, I want the movie's details, so that I can decide to book it.
  - AC-05: Detail page shows title, synopsis, director, cast, genre, duration, rating, and poster.
  - AC-06: Detail page lists the movie's upcoming showtimes (weekday + Jalali date, start time, hall, price range).
  - AC-07: The page has a clear primary action to pick a showtime and go to its seat map.
- [ ] **US-3 Showtimes** — As a visitor, I want to see showtimes, so that I can pick a session.
  - AC-08: Showtimes are grouped by date showing weekday + Jalali date (via `fa-IR`), sorted chronologically; past showtimes are not bookable.
  - AC-09: Each showtime shows start time, hall name, and a seat-availability count (e.g. "۱۲ صندلی آزاد").
  - AC-10: Selecting a showtime opens its seat map page.
- [ ] **US-4 Interactive RTL seat map** — As a visitor, I want to see the hall and seat states, so that I know what I can pick.
  - AC-11: The seat map shows a screen indicator at the front and 8 rows x 10 seats, laid out right-to-left, row 1 nearest the screen.
  - AC-12: Each seat has exactly one visible state: available, selected, held, or sold, and each state has a distinct color **and** a non-color cue (icon/pattern) plus a legend.
  - AC-13: VIP rows are visually marked and show their price.
  - AC-14: The map polls the seat-state endpoint every 5 seconds and refreshes on window focus, so state changes by other users appear without a manual reload.
  - AC-15: The seat map is fully keyboard operable (move between seats, select/deselect with Enter/Space) and each seat exposes an accessible name with row, seat number, tier, price, and state.
  - AC-16: The map works on a 360 px-wide viewport without horizontal page scrolling.
- [ ] **US-5 Select seats** — As a visitor, I want to select up to 6 seats and see the total, so that I know the cost before booking.
  - AC-17: Clicking/tapping an available seat selects it; clicking again deselects it. Held and sold seats cannot be selected.
  - AC-18: Attempting to select a 7th seat is blocked and shows a Persian message that the limit is 6 seats; selection stays at 6.
  - AC-19: A summary panel shows selected seat labels, per-seat tier/price, and the total in Toman with Persian digits (e.g. "۳۶۰٬۰۰۰ تومان"); the total matches R3/R4.
- [ ] **US-6 Hold seats with expiry** — As a visitor, I want my selected seats held while I check out, so that nobody else takes them during checkout.
  - AC-20: A guest clicking "continue" is sent to login/register and returned to the same showtime after login, with no hold created.
  - AC-21: A logged-in user clicking "continue" creates an all-or-nothing hold for the selected seats; if any selected seat is already held or sold, **no** seats are held and a Persian "seat taken" message is shown with the map refreshed.
  - AC-22: The hold response includes an expiry timestamp exactly 600 seconds after creation; checkout shows a live countdown in Persian digits (mm:ss).
  - AC-23: The server rejects payment for an expired hold; when the countdown reaches 00:00 the UI shows "hold expired", returns the user to the seat map, and the seats are available again.
  - AC-24: A user can cancel a hold from checkout; the seats become available immediately. While a hold is active, the same user may not hold the same seats again (no duplicate holds).
- [ ] **US-7 Simulated payment** — As a logged-in user, I want to pay (simulated) so that my booking is confirmed.
  - AC-25: Checkout shows seats, price breakdown, total, countdown, and a "pay" button; no card data is collected.
  - AC-26: Payment succeeds by default, inside one atomic transaction that converts the user's active, unexpired hold into a confirmed booking.
  - AC-27: Tests can force failure deterministically through a documented request flag (boolean, e.g. `simulate_failure`) frozen in the OpenAPI contract; when absent/false the payment succeeds.
- [ ] **US-8 Payment failure handling** — As a user whose payment failed, I want my seats released, so that I am not blocked and others can book them.
  - AC-28: On simulated failure, all holds of that attempt are released immediately, the seats show as available on the seat map, no booking/ticket code exists, and the API returns a clear failure status.
  - AC-29: The UI shows a Persian failure message with an action to return to the seat map; the user may select seats and try again.
  - AC-30: Paying an already-expired hold returns a Persian "hold expired" error and releases nothing else; paying an already-paid hold does not create a second booking (idempotent rejection).
- [ ] **US-9 Booking confirmation with ticket code** — As a user, I want a ticket code, so that I can prove my booking.
  - AC-31: A successful payment shows a confirmation page with movie, hall, date/time (weekday + Jalali date), seat labels, total, and a unique ticket code (`CT-` + 6 uppercase alphanumerics, e.g. `CT-7K2M9Q`), rendered LTR-isolated inside the RTL page.
  - AC-32: Ticket codes are unique across all bookings; the confirmation URL is only viewable by the booking's owner (others get 404/403).
  - AC-33: Refreshing the confirmation page shows the same booking, not a new one.
- [ ] **US-10 My tickets** — As a logged-in user, I want my bookings listed, so that I can review them later.
  - AC-34: "My tickets" lists the user's confirmed bookings, newest first, with movie title, date/time, seats, total, and ticket code.
  - AC-35: Another user's bookings are never shown; an empty list shows a Persian empty state.
  - AC-36: Logged-out visitors opening "My tickets" are redirected to login.
- [ ] **US-11 Register / login / logout** — As a visitor, I want an account, so that I can book.
  - AC-37: Registration accepts display name, email, password (min 8 chars); duplicate email returns a Persian error; success logs the user in.
  - AC-38: Login with wrong credentials returns one generic Persian error (no hint whether the email exists).
  - AC-39: Logout invalidates the server-side session; after logout, booking endpoints return 401 and "My tickets" redirects to login.
  - AC-40: Passwords are never stored or logged in plaintext (stored only as a salted hash).
- [ ] **US-12 No double-booking under concurrency** — As the business, I want a seat confirmed at most once, so that two buyers never get the same seat.
  - AC-41: When N (>= 10) concurrent requests try to hold the same seat for the same showtime, exactly 1 succeeds and the others get HTTP 409 with a "seat taken" error code.
  - AC-42: When 2 users hold different seats and both pay concurrently, both bookings succeed; when 2 users race to confirm the same seat (e.g. hold expired and re-held), exactly 1 booking is confirmed and the other gets a clear "seat taken" (409) error.
  - AC-43: A direct database attempt to insert a second confirmed booking for the same (showtime, seat) fails at the constraint level (verified by an automated test).
  - AC-44: The unique constraint covers confirmed bookings only, so that released/expired/failed holds never block a later booking of the same seat.
- [ ] **US-13 Cinematic interactive 3D hero** — As a visitor, I want an impressive interactive 3D hero, so that the site feels like a cinema.
  - AC-45: The landing hero loads the Blender-built cinema GLB model interactively in a React Three Fiber canvas (`three` + `@react-three/fiber` + `@react-three/drei`) with an accessible label; when WebGL is unavailable, `prefers-reduced-motion: reduce` is set, or the GLB fails to load, the canvas is replaced by the fallback still image.
  - AC-46: GSAP entrance motion plays on load (and may animate hero camera/object where sensible); with `prefers-reduced-motion: reduce`, all motion is disabled, the fallback still is shown, and content is immediately visible.
  - AC-47: The fallback poster has alt text and is <= 400 KB; the GLB is <= 3 MB and <= 200,000 triangles; the hero is usable at 360 px width, and the canvas does not block page scroll or interaction with the headline and CTA.

## Functional requirements
- FR-01 Catalog: seeded fictional movies (Persian title/synopsis, genre, duration, rating, director, cast, poster asset) exposed via a read API; list and detail pages.
- FR-02 Showtimes: seeded showtimes per movie (hall, start datetime in UTC, seat price tiers); list by movie; past showtimes not bookable; dates shown as weekday + Jalali date.
- FR-03 Seat map data: per showtime, return all 80 seats with label, row, seat number, tier, price, and effective state (`available | held | sold`); "held" includes unexpired holds only.
- FR-04 Seat selection UI: client-side selection state, max 6, total calculation preview, accessible keyboard model; seat state polled every 5 s and refreshed on focus.
- FR-05 Hold creation: authenticated, all-or-nothing, transactional; creates hold rows with `expires_at = now + 600s`; rejects if any seat is sold, held by another user, or count > 6; returns hold id, seats, expiry.
- FR-06 Hold lifecycle: expiry is evaluated server-side on every read/write (`expires_at > now`); a cleanup sweep (on startup/periodic) marks stale holds expired; users can release their own hold early.
- FR-07 Payment simulation: authenticated; validates hold ownership, active status, unexpired, seat count <= 6; success path confirms booking atomically; failure path releases holds; failure forced by the documented `simulate_failure` request flag frozen in OpenAPI.
- FR-08 Booking confirmation: creates booking + booking_seats (confirmed) + unique ticket code (`CT-` + 6 uppercase alphanumerics); confirmation page and read endpoint restricted to owner.
- FR-09 My tickets: authenticated list of the user's confirmed bookings.
- FR-10 Accounts: register, login, logout, current-user endpoint; sessions in HttpOnly cookie backed by server-side session store; email normalized (trim, lowercase) and unique.
- FR-11 Guest gating: guests can browse all read pages; hold/pay/my-tickets require auth; after login the user returns to the intended showtime page.
- FR-12 Conflict handling: seat conflicts return HTTP 409 with a machine-readable code (e.g. `SEAT_TAKEN`) and the conflicting seat labels; UI shows a Persian message and refreshes the map.
- FR-13 Persian formatting: all UI copy Persian; prices (with "تومان"), counts, times, and dates in Persian digits; dates as weekday + Jalali date via `fa-IR`; Latin ticket codes rendered LTR-isolated.
- FR-14 States: loading, empty, error, and not-found states exist in Persian for every data view.
- FR-15 Seed/demo data: a deterministic seed script creates user-free demo data (movies, showtimes, seats); it is idempotent and never seeds real personal data.
- FR-16 Hero: Blender-built cinema-themed 3D model exported as an optimized GLB (<= 3 MB, <= 200k triangles), lazy-loaded and displayed interactively with React Three Fiber (`three`, `@react-three/fiber`, `@react-three/drei`), with GSAP motion where sensible; a rendered still image is used only as fallback (WebGL unsupported, reduced motion, or GLB load failure). WebGL is in scope for the hero only.

## Non-functional requirements
- NFR-01 **Persian RTL**: `<html lang="fa" dir="rtl">`; layout, navigation, forms, seat map, and modals are RTL-correct; no clipped or reversed text in Chrome/Firefox at 360 px and 1280 px.
- NFR-02 **Font**: Vazirmatn (npm package `vazirmatn@33.0.3`, OFL) self-hosted as woff2 with `font-display: swap`; OFL license notice included; no runtime dependency on a font CDN.
- NFR-03 **Persian numerals & calendar**: user-visible numbers use Persian digits; prices shown with "تومان"; dates show weekday + Jalali date via `Intl.DateTimeFormat('fa-IR')`; server stores UTC, displays Asia/Tehran.
- NFR-04 **Dark cinematic UI**: consistent dark theme (near-black surfaces, warm accent, high-contrast text), coherent spacing/typography tokens; no light-mode requirement.
- NFR-05 **Responsive**: usable from 360 px to 1440 px; no horizontal page scroll on primary pages.
- NFR-06 **Accessibility**: target WCAG 2.1 AA — keyboard-operable seat map and forms, visible focus, 4.5:1 text contrast, state not conveyed by color alone, labeled inputs, `aria-live` announcements for hold expiry and errors, hero canvas with accessible label and text alternatives for fallback content.
- NFR-07 **Motion**: GSAP animations (page entrance and hero camera/object motion where sensible) respect `prefers-reduced-motion`; with reduced motion the hero shows the fallback still and content is immediately visible; no animation blocks interaction.
- NFR-08 **Performance**: on local seeded data, API read p95 <= 300 ms; home LCP <= 2.5 s on a desktop broadband profile; seat map interactive within 1 s of data load; fallback hero image <= 400 KB; hero GLB <= 3 MB and <= 200k triangles.
- NFR-09 **Browser support**: latest two versions of Chrome, Edge, Firefox, Safari; mobile Chrome/Safari.
- NFR-10 **Password security**: passwords hashed with a slow salted KDF (argon2id or bcrypt); min length 8; never logged or returned by any API.
- NFR-11 **Session security**: HttpOnly, SameSite=Lax cookie (Secure in production); session token random (>= 128 bits); logout invalidates server-side; session expiry >= 24 h.
- NFR-12 **Authorization**: hold, release, pay, booking, and my-tickets endpoints require a valid session and enforce ownership (another user's resource returns 404/403); guest write attempts return 401.
- NFR-13 **Input validation**: server-side validation of email format, password length, seat ids (must belong to the showtime), seat count (1..6), and the `simulate_failure` flag; generic error messages for auth failures.
- NFR-14 **Concurrency**: SQLite in WAL mode with serialized write transactions (`BEGIN IMMEDIATE`); unique constraints enforce R5 (one confirmed booking per showtime+seat) and one active hold per showtime+seat; conflicts map to HTTP 409, never 500.
- NFR-15 **No secrets / offline**: no external API keys, no real payment calls, no third-party runtime trackers; secrets (if any) only via env vars, never committed.
- NFR-16 **Logging**: structured server logs for auth, hold, payment, and conflict events without passwords, session tokens, or full emails.
- NFR-17 **Testing**: automated API tests covering auth, hold TTL expiry, max-seat rule, payment success/failure, the concurrency invariant (AC-41..AC-44), and authorization; frontend passes type-check and production build.
- NFR-18 **Privacy**: only display name and email stored; no real payment data; fictional content only.
- NFR-19 **Hero 3D delivery**: React Three Fiber / three.js code is lazy-loaded in a separate chunk so it does not block first paint; the canvas render loop is paused when the hero is off-screen or the tab is hidden; the canvas never causes horizontal overflow on mobile (360 px) and never captures scroll or blocks clicks on the headline/CTA; WebGL/3D is used for the hero only.

## MVP cut line
**Ship the smallest end-to-end loop that proves the no-double-booking guarantee**: one cinema/hall,
seeded fictional movies and showtimes, guest browsing, register/login/logout, an interactive RTL
seat map with held/sold/selected states, a 10-minute hold, simulated payment (success + forced
failure), a unique ticket code, and "My tickets" — with Persian RTL UI, Vazirmatn, dark cinematic
styling, and an interactive Blender-built GLB hero rendered with React Three Fiber and GSAP motion
(still-image fallback). Everything listed under "Out of scope" is cut.

## Out of scope
- Real payment gateway, real card data, refunds, cancellations, or price changes after hold.
- Multiple cinemas, cities, screens, or seat-layout editor; dynamic hall configuration.
- Real movie data, real posters/trailers (all content fictional/generated).
- Email verification, password reset, social/OAuth login, profile editing, admin panel.
- Notifications (email/SMS/push), waitlists, discount codes, wallets, loyalty points, group bookings.
- Real-time WebSocket/SSE push for seat updates (5 s polling is enough for MVP).
- Runtime WebGL/3D anywhere outside the hero (3D seat map, 3D page transitions, background 3D scenes); sound and video backgrounds.
- Languages other than Persian, light theme, native mobile apps, PWA/offline mode.
- Rate limiting beyond basic login throttling; audit dashboards; analytics.

## Resolved decisions (Gate 1, 2026-12-24)
Gate 1 review outcome: the human requested a revision that **keeps the MVP scope unchanged** and
changes only the hero requirement — from pre-rendered stills to an interactive WebGL hero built
from a Blender model exported as GLB and displayed with React Three Fiber; the rendered still is
the fallback only. All other scope, rules (R1–R7), and requirements stand. Status: revised
requirements re-submitted for Gate 1 approval.
1. **Prices**: shown in Toman with "تومان" in Persian digits (e.g. "۱۲۰٬۰۰۰ تومان"); demo values 120,000 (standard) / 180,000 (VIP) Toman.
2. **Payment failure test hook**: forced by a documented request flag (boolean, e.g. `simulate_failure`) frozen in the OpenAPI contract; absent/false = success.
3. **Ticket code**: `CT-` + 6 uppercase alphanumerics (e.g. `CT-7K2M9Q`), rendered LTR-isolated.
4. **Seat-map refresh**: polling every 5 s plus refresh on window focus; no WebSocket/SSE.
5. **Showtime dates**: weekday + Jalali date (via `fa-IR`), e.g. "چهارشنبه ۳ دی", with start time in Persian digits.

## Open questions
None blocking — all five prior open questions are resolved above; any further changes go through
the architect + coordinator approval gate.
