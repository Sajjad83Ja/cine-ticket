# CineTicket API (`apps/api`)

FastAPI + SQLite (stdlib `sqlite3`, no ORM) backend for CineTicket. Implements
`api/cinema-ticket/openapi.yaml` v1.0.0 (frozen contract) and `docs/cinema-ticket/architecture.md`.

Requires Python >= 3.13 (tested on 3.14.7) and `uv`.

## Commands

```bash
cd apps/api
uv sync                              # create .venv and install deps (incl. dev group)
uv run python -m app.seed            # deterministic, idempotent seed (80 seats, 6 movies, 3 days of showtimes)
uv run pytest -q                     # full API + concurrency test suite
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Production single-origin: build the frontend (`apps/web` -> `apps/web/dist`), then start uvicorn;
the API serves `apps/web/dist` with SPA fallback for non-`/api` GETs and JSON 404 for unknown
`/api/*`. Startup also runs `init_db` + a 30 s expiry sweep task, and seeds the catalog if the
movies table is empty (`CT_DB_PATH` must be writable).

## Environment

| Variable | Default | Purpose |
|---|---|---|
| `CT_DB_PATH` | `apps/api/data/cineticket.db` | SQLite file path |
| `CT_COOKIE_SECURE` | `0` | `1` adds `Secure` to the `ct_session` cookie |
| `CT_WEB_DIST` | `../web/dist` | Built SPA directory to serve |

Hold TTL is fixed at 600 s; session TTL is 7 days (architecture §7/§9).

## Layout

```
app/
  main.py      app factory, error envelope handlers (incl. 422 -> 400), static + SPA fallback, sweep task
  config.py    Settings (env); create_app(settings) for tests
  db.py        PRAGMAs (foreign_keys, WAL, synchronous=NORMAL, busy_timeout=10000), BEGIN IMMEDIATE tx + purge, sweep
  schema.sql   tables, PKs (seat_locks(showtime_id, seat_id), booking_seats(showtime_id, seat_id)), indexes
  seed.py      python -m app.seed (idempotent) + seed_if_empty on startup
  security.py  argon2id hashing, session tokens (SHA-256 stored), login throttle (10 failures / 10 min per email)
  schemas.py   Pydantic request models
  errors.py    ApiError + contract error envelope helpers
  deps.py      settings, optional session, required session
  routers/     auth, movies, showtimes, holds, bookings
  services/    auth, catalog, holds, payments
tests/         pytest suite (auth, catalog, seat map, holds, payments, concurrency, DB invariants)
```

## Contract notes

Small clarifications where the OpenAPI text leaves a detail open; no schema changes.

- **Error envelope everywhere.** Non-2xx responses always use `{error:{code,message,details}}`.
  FastAPI's 422 validation errors are rewritten to `400 VALIDATION_ERROR` (with `details.field`
  when known). Unknown `/api/*` paths return JSON `404 NOT_FOUND`; an unsupported method returns
  `400 VALIDATION_ERROR`. Unhandled exceptions return `500 INTERNAL_ERROR` with no stack trace.
- **Hold seat validation order.** For `POST /api/holds`: >6 unique seat ids -> `409
  HOLD_LIMIT_EXCEEDED {requested_seats, max_seats}` (checked before format validation); empty,
  duplicate, malformed, or unknown seat ids -> `400 VALIDATION_ERROR`. A missing showtime is
  `404 NOT_FOUND`; a started showtime is `409 SHOWTIME_PAST` (checked after showtime lookup and
  before seat locking).
- **Seat map ownership.** `GET /api/showtimes/{id}/seats` sets `held_by_me:true` and `hold_id`
  only for an unexpired hold owned by the requesting session; guests and other users see
  `state:"held"`, `held_by_me:false`, `hold_id:null`.
- **Pay request body.** `POST /api/holds/{id}/pay` accepts an empty body, `{}`, or
  `{simulate_failure: bool}`. `simulate_failure` must be a JSON boolean (strings/numbers/null
  -> `400 VALIDATION_ERROR {field: "simulate_failure"}`). A malformed JSON body or a non-JSON
  `Content-Type` on a mutating API request with a body -> `400 VALIDATION_ERROR` (CSRF stance,
  architecture §7).
- **Pay after showtime start (contract v1.0.1).** `POST /api/holds/{id}/pay` checks, in order:
  already paid -> `409 HOLD_ALREADY_PAID`; expired/released/failed or `expires_at <= now` ->
  `409 HOLD_EXPIRED`; showtime started (`starts_at <= now`) -> releases the hold's seat locks,
  sets the hold to `expired`, commits, and returns `409 SHOWTIME_PAST {showtime_id}` with no
  booking; this runs before `simulate_failure`. A later pay on the same hold then returns
  `409 HOLD_EXPIRED`.
- **Hold id format.** A malformed `hold_id`/`booking_id` in the path (`^[0-9a-f]{32}$`) ->
  `400 VALIDATION_ERROR`; a well-formed id that is unknown or owned by another user ->
  `404 NOT_FOUND` (ownership never leaks existence).
- **`GET /api/holds/{id}` effective status.** Returns `status:"expired"` when the stored status is
  `active` and `expires_at <= now`, without writing (same for seat-map state and `is_past`).
- **Seed showtimes.** 3 days from the Tehran run date, local 18:00 and 21:00 Asia/Tehran (UTC+03:30,
  no DST) stored as UTC; unique `(movie_id, starts_at)`. `python -m app.seed` is idempotent.
- **Login throttle.** In-memory, per process, keyed by normalized email; resets on success and
  returns `429 RATE_LIMITED {retry_after_seconds}`.
- **`health` endpoint.** `GET /api/health` is registered explicitly before the SPA catch-all so it
  never falls through to static serving.
- **Ticket codes.** `CT-` + 6 chars from `ABCDEFGHJKLMNPQRSTUVWXYZ23456789`, generated with
  `secrets.choice`; unique constraint with retry (max 8) on collision.

## Security headers

Every response (API JSON, SPA HTML/assets, error envelopes, CSRF rejections) carries:

- `X-Content-Type-Options: nosniff`
- `Referrer-Policy: no-referrer`
- `X-Frame-Options: DENY`
- `Content-Security-Policy`: `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self' blob: data:; worker-src 'self' blob:; media-src 'self' blob:; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'`

CSP rationale: the Vite build emits external module scripts only (no inline `<script>`), so
`script-src 'self'` is enough; React/GSAP set inline `style` attributes, so `style-src` allows
`'unsafe-inline'`; Vazirmatn and posters are self-hosted; three.js `GLTFLoader` loads embedded
textures (and the optional DRACO decoder) through `blob:` URLs, hence `img-src`/`connect-src`/
`worker-src` include `blob:`. No `'unsafe-eval'` is granted.

## Notes

- Passwords: `argon2-cffi` 25.1.0 has a working cp314 wheel on this machine (no bcrypt fallback
  needed). Params: time_cost=3, memory_cost=65536, parallelism=4, hash_len=32, salt_len=16.
- Tests use a temp DB per test via an explicit `Settings` object passed to `create_app`; the
  concurrency tests (`tests/test_concurrency.py`) start a real uvicorn server on an ephemeral port
  and issue threaded `httpx` requests (10-thread seat race, concurrent pay race, defensive
  `booking_seats` conflict). `tests/test_db_invariants.py` verifies AC-43/AC-44 directly in SQLite.
