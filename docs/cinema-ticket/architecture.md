# Architecture — CineTicket (cinema-ticket)

Version 1.0 — 2026-12-24 — Status: submitted for Gate 2 (architecture + API contract v1.0.0 freeze).
Source of truth: `docs/cinema-ticket/requirements.md` v1.1. Contract: `api/cinema-ticket/openapi.yaml` (v1.0.0).
Companions: `docs/cinema-ticket/task-board.md`, `docs/cinema-ticket/test-matrix.md`.
Changes to the contract or this design require the architect + coordinator approval gate and a version note.

## 1. Stack and rationale
| Area | Choice | Rationale |
|------|--------|-----------|
| Backend | Python 3.14, FastAPI, uvicorn, Pydantic v2 | Fixed by intake; sync `def` routes run in the threadpool, enough for 50 browsers. |
| Database | SQLite via stdlib `sqlite3`, no ORM | Explicit SQL gives full control of `BEGIN IMMEDIATE` and composite PK constraints; 6 movies / 80 seats needs no ORM. |
| Passwords | `argon2-cffi` (argon2id, explicit params) | NFR-10; never passlib. Fallback to `bcrypt` only if no cp314 wheel exists (record in run log). |
| Sessions | Opaque 256-bit token; SHA-256 hash in `sessions`; HttpOnly cookie `ct_session` | Server-side invalidation on logout (AC-39); a DB leak does not yield usable tokens. |
| Tests | pytest + FastAPI TestClient (httpx) + `threading` | API tests plus real-SQLite concurrency tests (AC-41..44). |
| Frontend | React 19 + TypeScript + Vite 7, react-router-dom 7, `vazirmatn@33.0.3` self-hosted woff2 | Fixed by intake; React 19 pairing is required by R3F v9; no font CDN (NFR-02). |
| 3D hero | `three`, `@react-three/fiber`, `@react-three/drei`, `gsap`, lazy chunk | AC-45..47, NFR-19; WebGL only for the hero. |
| Serving | FastAPI serves `apps/web/dist` + SPA fallback; Vite dev proxies `/api` | Single origin in production -> cookie works, no CORS/CSRF surface. |

Pinned loosely in `apps/api/pyproject.toml` (uv): `fastapi>=0.115,<1.0`, `uvicorn>=0.30,<1.0`,
`pydantic>=2.9,<3`, `argon2-cffi>=23.1,<26`; dev: `pytest>=8,<10`, `httpx>=0.27,<1`.
`apps/web/package.json`: `react ^19`, `react-dom ^19`, `react-router-dom ^7`, `three`,
`@react-three/fiber ^9`, `@react-three/drei ^10`, `gsap ^3.13`, `vazirmatn 33.0.3` (exact);
dev: `vite ^7`, `typescript`, `@vitejs/plugin-react`, `@types/react`, `@types/react-dom`.
Vitest is optional and not required by any AC.

## 2. Components and data flow
```mermaid
flowchart LR
  subgraph Web["apps/web (frontend-dev)"]
    Pages["Pages: Home, MovieDetail, SeatMap, Auth, Checkout, Confirmation, MyTickets"]
    UI["SeatMap grid, Countdown, SelectionSummary, Hero (lazy Hero3D + poster fallback)"]
    Lib["lib: api.ts, format.ts (fa digits, Toman, Jalali), auth context"]
  end
  subgraph API["apps/api (backend-dev)"]
    Routers["Routers: auth, movies, showtimes, holds, bookings"]
    Services["Services: auth/session, catalog, holds (locking), payments (booking), security"]
    DBLayer["db.py: connection, PRAGMAs, BEGIN IMMEDIATE tx helper, purge, schema"]
  end
  DB[("SQLite WAL: data/cineticket.db")]
  Assets["assets/3d (3d-specialist) -> apps/web/public/hero/"]
  Pages --> Lib -->|"/api/* (dev: Vite proxy; prod: same origin)"| Routers --> Services --> DBLayer --> DB
  UI --> Pages
  Assets -.copy.-> UI
```

- **Frontend pages/routes** (`react-router-dom`): `/` Home, `/movies/:id` MovieDetail,
  `/showtimes/:id` SeatMap, `/login`, `/register`, `/checkout/:holdId` Checkout (auth),
  `/bookings/:id` Confirmation (auth), `/tickets` MyTickets (auth), `*` Persian not-found.
  Guest "continue" goes to `/login?next=/showtimes/:id` and returns to `next` after login
  (AC-20). Refresh on checkout/confirmation resumes from the URL (AC-33).
- **Frontend modules**: `lib/api.ts` is the only fetch wrapper: `credentials: 'same-origin'`,
  JSON, parses the `{error:{code,message,details}}` envelope and maps `code` -> Persian copy
  (raw English `message` is never displayed). `lib/format.ts`: Persian digits, Toman formatting,
  `Intl.DateTimeFormat('fa-IR')` weekday + Jalali date in `Asia/Tehran`, and LTR isolation
  (`<bdi dir="ltr">`) for ticket codes. `components/Hero.tsx` dynamically imports `Hero3D.tsx`
  (R3F) so three.js lands in a separate chunk; fallback poster otherwise.
- **3D asset handoff**: `3d-specialist` delivers `assets/3d/hero.glb` (<= 3 MB, <= 200k tris),
  `assets/3d/hero-poster.webp` (<= 400 KB), `assets/3d/README.md` BEFORE the hero task starts
  (T1 before T15); `frontend-dev` copies both into `apps/web/public/hero/`.
- **Backend modules** (`apps/api/app/`): `main.py` (app factory, error handlers, auth
  dependency, static + SPA fallback), `db.py`, `schema.sql`, `seed.py`, `schemas.py` (Pydantic),
  `security.py`, `routers/{auth,movies,showtimes,holds,bookings}.py`,
  `services/{auth,catalog,holds,payments}.py`. A startup task runs the expiry sweep every 30 s.
- **Data flow**: browser -> static SPA or `/api/*` -> router -> service -> one write transaction
  (`BEGIN IMMEDIATE`) or one read query -> SQLite file. Seat polling is `GET /api/showtimes/{id}/seats`
  every 5 s + on window focus (no WebSocket/SSE).

## 3. Use cases
```mermaid
flowchart LR
  G((Guest)) --- U1[Browse movies & movie detail]
  G --- U2[View showtimes & seat map]
  G --- U3[Register / login]
  R((Registered user)) --- U4[Select up to 6 seats]
  R --- U5[Create 10-min hold]
  R --- U6[Cancel hold]
  R --- U7[Pay simulated]
  R --- U8[View confirmation + ticket code]
  R --- U9[My tickets]
  R --- U10[Logout]
  U2 --> U4 --> U5 --> U7
  U7 -->|success| U8
  U7 -->|failure: seats released| U4
  U5 -->|expired: seats released| U4
  U8 --- U9
  G -. login required for hold/pay/bookings .-> U5
```

## 4. Data model
All timestamps are fixed-format UTC strings `YYYY-MM-DDTHH:MM:SSZ` (lexicographic compare = time
compare). Money is integer Toman. Seat ids are labels `R{row}-S{seat}` without padding
(`R3-S7`, rows 1-8, seats 1-10; rows 1-6 `standard` 120000, rows 7-8 `vip` 180000).

```mermaid
classDiagram
  class users {
    id INTEGER PK
    email TEXT UNIQUE
    display_name TEXT
    password_hash TEXT
  }
  class sessions {
    token_hash TEXT PK
    user_id INTEGER FK
    expires_at TEXT
  }
  class movies {
    id INTEGER PK
    slug TEXT UNIQUE
    title TEXT
    synopsis TEXT
    director TEXT
    cast_json TEXT
    genre TEXT
    duration_minutes INTEGER
    rating REAL
    poster_url TEXT
  }
  class showtimes {
    id INTEGER PK
    movie_id INTEGER FK
    hall TEXT
    starts_at TEXT
  }
  class seats {
    id TEXT PK
    row_no INTEGER
    seat_no INTEGER
    tier TEXT
    price INTEGER
  }
  class holds {
    id TEXT PK
    user_id INTEGER FK
    showtime_id INTEGER FK
    status TEXT
    expires_at TEXT
  }
  class hold_seats {
    hold_id TEXT FK
    seat_id TEXT FK
    PK hold_id_seat_id
  }
  class seat_locks {
    showtime_id INTEGER
    seat_id TEXT FK
    hold_id TEXT FK
    user_id INTEGER
    expires_at TEXT
    PK showtime_id_seat_id
  }
  class bookings {
    id TEXT PK
    user_id INTEGER FK
    showtime_id INTEGER FK
    hold_id TEXT UNIQUE FK
    total INTEGER
    ticket_code TEXT UNIQUE
    created_at TEXT
  }
  class booking_seats {
    showtime_id INTEGER
    seat_id TEXT FK
    booking_id TEXT FK
    PK showtime_id_seat_id
  }
  users "1" --> "*" sessions
  users "1" --> "*" holds
  users "1" --> "*" bookings
  movies "1" --> "*" showtimes
  holds "1" --> "*" hold_seats
  holds "1" --> "*" seat_locks
  holds "1" --> "0..1" bookings : paid_as
  bookings "1" --> "*" booking_seats
  showtimes "1" --> "*" seat_locks
  showtimes "1" --> "*" booking_seats
  seats "1" --> "*" seat_locks
  seats "1" --> "*" booking_seats
```

Constraints and indexes (in `schema.sql`):
- `seat_locks` PK `(showtime_id, seat_id)` = at most one active hold per (showtime, seat); a row
  exists only while its hold is active and unexpired (deleted on release/expiry/failure).
- `booking_seats` PK `(showtime_id, seat_id)` = at most one confirmed booking per (showtime, seat)
  (R5, AC-43); it holds no holds, so released/expired/failed holds never block (AC-44).
- `bookings.ticket_code` UNIQUE, `bookings.hold_id` UNIQUE (one booking per hold);
  `holds.status` in `active | paid | released | expired | failed`; hold/booking ids are UUID4 hex.
  `seats` is the 80-row fixed hall layout (tier + price) shared by all showtimes (one hall).
- Indexes: `seat_locks(expires_at)`, `holds(status, expires_at)`, `booking_seats(booking_id)`,
  `bookings(user_id, created_at DESC)`, `sessions(user_id)`, `showtimes(movie_id, starts_at)`.
- PRAGMAs: `foreign_keys=ON`, `journal_mode=WAL`, `synchronous=NORMAL`, `busy_timeout=10000`;
  one connection per request (sync routes -> threadpool).

## 5. Seat locking, expiry and sweep algorithm (exact)
Effective seat state for a showtime: sold if a `booking_seats` row exists; held if a `seat_locks`
row exists with `expires_at > now`; otherwise available. Expired locks are ignored by that
predicate (and purged on the next write), so expired holds never block a seat (R1, AC-23, AC-44).

Every write transaction starts with `BEGIN IMMEDIATE` (SQLite single-writer lock; waits up to
`busy_timeout`) and immediately runs the **purge**:

```sql
DELETE FROM seat_locks WHERE expires_at <= :now;
UPDATE holds SET status = 'expired' WHERE status = 'active' AND expires_at <= :now;
```

Then, inside the same transaction:

1. **Create hold** (`POST /api/holds`): validate body (`1..6` unique seat ids; >6 ->
   `409 HOLD_LIMIT_EXCEEDED`), load showtime (`404 NOT_FOUND`; `starts_at <= now` ->
   `409 SHOWTIME_PAST`), verify every seat id exists in `seats` (else `400 VALIDATION_ERROR`).
   Conflicts: `booking_seats` OR `seat_locks` rows for `(showtime_id, seat_id)` (a lock held by
   the same user also conflicts, AC-24). Any conflict -> `ROLLBACK` -> `409 SEAT_TAKEN
   {conflicting_seats:[...]}`, nothing written (all-or-nothing, AC-21). Else insert `holds`
   (`status='active'`, `expires_at = now + 600`), `hold_seats`, and one `seat_locks` row per seat
   (PK collision -> `ROLLBACK` -> `409 SEAT_TAKEN`); `COMMIT` -> `201`. Total = sum of
   `seats.price` server-side.
2. **Release** (`DELETE /api/holds/{id}`): load hold (owner only, else `404 NOT_FOUND`). If
   `paid` -> `409 HOLD_ALREADY_PAID`. If `active` and unexpired -> delete its `seat_locks`,
   `status='released'`. Idempotent: already released/expired/failed returns `200` with current
   status. `COMMIT`.
3. **Pay** (`POST /api/holds/{id}/pay`): load hold (owner only, else `404`). If `status='paid'`
   -> `409 HOLD_ALREADY_PAID {booking_id}` (no second booking, AC-30). If status is not `active`
   (expired by purge, released, failed) or `expires_at <= now` -> purge its locks if any ->
   `COMMIT` -> `409 HOLD_EXPIRED`. If the showtime has already started (`starts_at <= now`) ->
   delete `seat_locks` for the hold, `status='expired'`, `COMMIT` -> `409 SHOWTIME_PAST
   {showtime_id}` (AC-08; contract v1.0.1, defect D1). If `simulate_failure` is true -> delete `seat_locks` for the
   hold, `status='failed'`, `COMMIT` -> `402 PAYMENT_FAILED {hold_id, released_seats}` (AC-28).
   Otherwise: verify seat count <= 6 (else `409 HOLD_LIMIT_EXCEEDED`), generate ticket code
   `CT-` + 6 chars from `ABCDEFGHJKLMNPQRSTUVWXYZ23456789` via `secrets.choice` (retry on
   `ticket_code` UNIQUE collision, max 8), insert `bookings` + `booking_seats` (one per hold
   seat), delete the hold's `seat_locks`, set `status='paid'`, `COMMIT` -> `201` Booking. An
   `IntegrityError` on `booking_seats` (defensive; AC-42) -> `ROLLBACK` -> `409 SEAT_TAKEN`.
4. **Reads** never write: `GET /api/showtimes/{id}/seats` computes state in one query joining
   `seats`, `booking_seats` and `seat_locks ... AND expires_at > :now`, with
   `held_by_me = lock.user_id == session_user` and `hold_id` (owner only) to resume checkout.
   `GET /api/holds/{id}` reports effective status `expired` when `status='active' AND
   expires_at <= now` without writing.
5. **Sweep**: the same purge SQL runs at startup and every 30 s in a background task (separate
   `BEGIN IMMEDIATE`); housekeeping only — correctness never depends on it.

Owner checks use `WHERE id=? AND user_id=?`; non-owned resources return `404 NOT_FOUND` (AC-32).

## 6. Sequence diagrams

### 6.1 Hold creation with conflict
```mermaid
sequenceDiagram
  autonumber
  participant B as Browser
  participant A as API (holds)
  participant D as SQLite
  B->>A: POST /api/holds {showtime_id, seats:[R3-S7, R7-S2]}
  A->>A: session required (401 UNAUTHENTICATED), validate 1..6 unique ids
  A->>D: BEGIN IMMEDIATE
  A->>D: purge expired seat_locks / holds
  A->>D: SELECT conflicts from booking_seats UNION seat_locks
  alt any seat sold or held (by anyone, incl. same user)
    A->>D: ROLLBACK
    A-->>B: 409 SEAT_TAKEN {conflicting_seats:["R7-S2"]}
  else all free
    A->>D: INSERT holds(active, expires_at=now+600), hold_seats, seat_locks
    Note right of D: seat_locks PK violation => ROLLBACK => 409 SEAT_TAKEN
    A->>D: COMMIT
    A-->>B: 201 Hold {id, seats, total, expires_at = created_at + 600s}
  end
```

### 6.2 Payment success
```mermaid
sequenceDiagram
  autonumber
  participant B as Browser (checkout)
  participant A as API (payments)
  participant D as SQLite
  B->>A: POST /api/holds/{id}/pay {} (or {simulate_failure:false})
  A->>D: BEGIN IMMEDIATE, then purge expired
  A->>D: SELECT hold WHERE id=? AND user_id=? (else 404 NOT_FOUND)
  A->>D: INSERT bookings (unique ticket_code, 8 retries) + booking_seats
  Note right of D: booking_seats PK (showtime_id, seat_id) is the final guard
  A->>D: DELETE seat_locks WHERE hold_id=?, UPDATE holds SET status='paid'
  A->>D: COMMIT
  A-->>B: 201 Booking {id, ticket_code:"CT-7K2M9Q", seats, total, showtime}
```

### 6.3 Payment failure and expiry
```mermaid
sequenceDiagram
  autonumber
  participant B as Browser
  participant A as API
  participant D as SQLite
  B->>A: POST /api/holds/{id}/pay {simulate_failure:true}
  A->>D: BEGIN IMMEDIATE, then purge, then load hold (owner)
  A->>D: DELETE seat_locks WHERE hold_id=?, UPDATE holds SET status='failed'
  A->>D: COMMIT (no booking, no ticket code)
  A-->>B: 402 PAYMENT_FAILED {hold_id, released_seats}
  Note over B: Persian failure message + "back to seat map"; seats available at once
  Note over B,D: Expiry: when countdown hits 00:00 UI shows "hold expired" and returns to the map. Server: GET /seats ignores locks with expires_at <= now, so seats already look available; pay returns 409 HOLD_EXPIRED and releases nothing else.
```

### 6.4 Concurrent race for the same seat
```mermaid
sequenceDiagram
  autonumber
  participant B1 as Browser A
  participant B2 as 9 other browsers
  participant A as API workers
  participant D as SQLite (single writer)
  par 10 concurrent POST /api/holds for R3-S7
    B1->>A: POST /api/holds [R3-S7]
    B2->>A: POST /api/holds [R3-S7] (x9)
  end
  A->>D: BEGIN IMMEDIATE #1 (others wait on write lock, busy_timeout 10 s)
  A->>D: purge, then no conflict, then INSERT hold + seat_locks R3-S7, then COMMIT
  A-->>B1: 201 Hold
  A->>D: BEGIN IMMEDIATE #2..#10 (serialized)
  A->>D: purge, then SELECT seat_locks finds R3-S7, then ROLLBACK
  A-->>B2: 409 SEAT_TAKEN (x9)
  Note over A,D: Same serialization for pay. If a hold expires, is purged and the seat is re-held, the old hold's pay sees status='expired' (409 HOLD_EXPIRED); at most one booking per (showtime, seat) can exist because of the booking_seats PK.
```

## 7. Auth and session design
- **Register** `POST /api/auth/register`: email normalized (`strip().lower()`), Pydantic validates
  format / password 8..128 / display name 1..60. argon2id hash (`time_cost=3, memory_cost=65536,
  parallelism=4, hash_len=32, salt_len=16`, random salt, PHC string). Duplicate email -> `409
  EMAIL_TAKEN`. Success inserts the user, creates a session, sets the cookie -> `201 {user}` (AC-37).
- **Login** `POST /api/auth/login`: normalize email, look up user; if missing verify against a
  dummy hash (equalized timing); failure -> `401 INVALID_CREDENTIALS`, one generic message
  (AC-38). In-memory throttle: >= 10 failures per email in 10 min -> `429 RATE_LIMITED`; reset on success.
- **Session**: token = `secrets.token_urlsafe(32)` (256 bits); DB stores only SHA-256 hex in
  `sessions.token_hash`; TTL 7 days (`CT_SESSION_TTL_SECONDS`, default 604800, >= 24 h per
  NFR-11). Cookie: `ct_session=<token>; HttpOnly; SameSite=Lax; Path=/; Max-Age=604800`
  (+ `; Secure` when `CT_COOKIE_SECURE=1`). Auth dependency hashes the cookie, checks
  `expires_at > now`; missing/invalid/expired -> `401 UNAUTHENTICATED`.
- **Logout** `POST /api/auth/logout`: delete the session row for the presented token hash and
  clear the cookie (`Max-Age=0`); always `204` (idempotent, AC-39).
- **Me** `GET /api/auth/me`: `200 {user}` or `401`. Guest read endpoints ignore the cookie
  except to compute `held_by_me` on the seat map.
- **CSRF stance**: no CSRF token. SameSite=Lax blocks cookies on cross-site POST; mutating
  endpoints require `Content-Type: application/json` (a cross-site HTML form cannot send it;
  logout is body-less POST, protected by Lax alone); no CORS headers are emitted (same-origin
  only). Auth/hold/booking responses send `Cache-Control: no-store`.
- **Authorization**: every hold/pay/release/booking query filters by `user_id = session user`;
  others get `404 NOT_FOUND`. Guests calling write endpoints get `401 UNAUTHENTICATED`.
- **Security notes**: no secrets in code (env `CT_COOKIE_SECURE`, `CT_DB_PATH`, `CT_WEB_DIST`);
  structured logs emit event, user_id, route, status, error code — never passwords, tokens, or
  full emails (mask `a***@example.com`); ticket codes from `secrets`; hold/booking ids UUID4;
  `simulate_failure` only affects the caller's own hold; static serving exposes only
  `apps/web/dist` with SPA fallback for non-`/api` GETs (unknown `/api/*` -> JSON `404 NOT_FOUND`);
  generic auth errors; no stack traces in responses.

## 8. API surface (summary; schema in `api/cinema-ticket/openapi.yaml` v1.0.0)
`GET /api/health` · `GET /api/movies` · `GET /api/movies/{movie_id}` ·
`GET /api/showtimes/{showtime_id}` · `GET /api/showtimes/{showtime_id}/seats` ·
`POST /api/auth/register` · `POST /api/auth/login` · `POST /api/auth/logout` ·
`GET /api/auth/me` · `POST /api/holds` · `GET /api/holds/{hold_id}` ·
`DELETE /api/holds/{hold_id}` · `POST /api/holds/{hold_id}/pay` ·
`GET /api/bookings` · `GET /api/bookings/{booking_id}`.

Error envelope: `{"error":{"code","message","details"}}`; codes: `VALIDATION_ERROR` (400),
`UNAUTHENTICATED`/`INVALID_CREDENTIALS` (401), `PAYMENT_FAILED` (402), `NOT_FOUND` (404),
`EMAIL_TAKEN`/`SEAT_TAKEN`/`HOLD_EXPIRED`/`HOLD_ALREADY_PAID`/`HOLD_LIMIT_EXCEEDED`/`SHOWTIME_PAST`
(409), `RATE_LIMITED` (429); `FORBIDDEN`, `INTERNAL_ERROR` reserved. `HOLD_ALREADY_PAID` and
`RATE_LIMITED` extend the recommended list (called out for Gate 2).

## 9. Seed data and configuration
- `uv run python -m app.seed` (idempotent, deterministic, no users): 80 `seats`; 6 movies with
  slugs `neon-harbor`, `paper-moons`, `midnight-tram`, `salt-and-star`, `echo-of-the-hall`,
  `the-last-projection`, `poster_url = /posters/<slug>.svg` (SVGs owned by frontend-dev in
  `apps/web/public/posters/`); 3 days of showtimes from the run date in `Asia/Tehran` (2 slots
  per movie per day, e.g. 18:00 and 21:00 local, stored UTC) keyed by UNIQUE `(movie_id,
  starts_at)` with `INSERT OR IGNORE`, hall `"سالن اصلی"`. Re-running never duplicates; past
  showtimes stay in the DB and are never listed as upcoming.
- Env: `CT_DB_PATH` (default `apps/api/data/cineticket.db`), `CT_COOKIE_SECURE` (0/1),
  `CT_WEB_DIST` (default `../web/dist`). `CT_HOLD_TTL_SECONDS = 600`; tests backdate `expires_at`.
- Run commands:
  - Backend: `cd apps/api && uv sync && uv run python -m app.seed && uv run uvicorn app.main:app --host 127.0.0.1 --port 8000` (`uv run pytest -q`).
  - Frontend: `cd apps/web && npm install && npm run dev` (http://localhost:5173, proxies `/api` to `http://127.0.0.1:8000`); `npm run build` -> `apps/web/dist`; `npm run typecheck` (`tsc --noEmit`).
  - Production single origin: build frontend, start the API, open http://127.0.0.1:8000 (API serves the SPA and `/api`).

## 10. Top 3 risks and mitigations
| # | Risk | Mitigation |
|---|------|------------|
| 1 | SQLite write contention or a race lets two holds/bookings win, or surfaces as 500 (AC-41, AC-42, NFR-14) | All writes are `BEGIN IMMEDIATE` with `busy_timeout=10000`; `seat_locks` PK and `booking_seats` PK are the hard guards; `IntegrityError` maps to 409; thread-based concurrency tests (10x same seat) and a direct-insert constraint test run in CI/local pytest. |
| 2 | Hold expiry/cleanup inconsistency: stale locks block seats or an expired hold gets paid (R1, AC-23, AC-30, AC-44) | Single predicate `expires_at > now`, locks exist only for active holds, purge runs inside every write transaction plus a 30 s sweep; reads treat expired as available; tests cover TTL boundary, pay-after-expiry, re-hold-after-release/expiry/failure. |
| 3 | 3D hero hurts first paint, mobile layout or has no fallback (AC-45..47, NFR-08, NFR-19) | Assets delivered before implementation with size/triangle budgets; R3F code lazy-loaded in its own chunk; WebGL detection + error boundary + `prefers-reduced-motion` -> poster fallback (<= 400 KB, alt text); loop paused off-screen/hidden; checked at 360 px. |

## 11. MVP cut line (restated)
Ship the smallest end-to-end loop that proves the no-double-booking guarantee: one cinema/hall,
seeded fictional movies and showtimes, guest browsing, register/login/logout, interactive RTL
seat map (held/sold/selected) with 5 s polling, a 10-minute hold, simulated payment (success +
`simulate_failure`), a unique `CT-XXXXXX` ticket code, and "My tickets" — Persian RTL UI,
Vazirmatn, dark cinematic styling, interactive Blender GLB hero via R3F + GSAP with still-image
fallback. Cut: real payments/refunds, multiple halls/cinemas, real content, email verification/
password reset/OAuth/admin, notifications, WebSockets/SSE, 3D outside the hero, other languages,
light theme, PWA, analytics.
