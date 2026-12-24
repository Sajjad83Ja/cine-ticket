# Defect log — CineTicket (cinema-ticket)

QA pass: 2026-12-24/25, Chromium headless + live API against the seeded single-origin server.
Max 2 repair attempts per defect; then escalate to the human.

| ID | Severity | Title | Steps | Expected | Actual | Owner | Status |
|----|----------|-------|-------|----------|--------|-------|--------|
| D1 | high | Paying a hold after its showtime has started confirms a booking | Insert a showtime starting ~6–8 s ahead; `POST /api/holds` for it (201); wait until `starts_at + 1.5 s`; `POST /api/holds/{id}/pay` | `409 SHOWTIME_PAST`, hold's seats released, no booking created (AC-08: past showtimes are not bookable) | `201` Booking created for an already-started showtime (`FAIL [AC-past-pay/SHOWTIME_PAST] hold=201 pay=201`) | backend-dev | **Fixed & retested PASS** (2026-12-25) |

## D1 resolution
- Contract clarification v1.0.1 (additive, coordinator gate): `POST /api/holds/{id}/pay` documents
  `409 SHOWTIME_PAST`; `docs/cinema-ticket/architecture.md` §5 step 3 updated.
- Fix (backend-dev, `apps/api/app/services/payments.py`): `pay_hold` joins `showtimes`; after the
  already-paid and expired checks (and before `simulate_failure`), if `starts_at <= now` it
  deletes the hold's `seat_locks`, sets the hold `expired`, commits, and raises
  `409 SHOWTIME_PAST {showtime_id}`; no booking is created.
- Regression test: `apps/api/tests/test_payments.py::test_pay_after_showtime_started_409_showtime_past`.
- Retest (2026-12-25): `.playwright-mcp/qa/retest_d1_result.txt` — 13/13 PASS:
  hold 201 → pay after start `409 SHOWTIME_PAST details={'showtime_id': 37}` → seat available,
  hold `expired`, 0 bookings, 0 `booking_seats`, 0 `seat_locks`; a normal pay on an upcoming
  showtime still returns 201 with ticket code `CT-…` and appears in `/api/bookings`.
  `uv run pytest -q -p no:warnings` → 44 passed. Frontend already maps `SHOWTIME_PAST` to Persian
  copy (`apps/web/src/content/fa.ts:49`); checkout shows it via the default error outcome.
- Attempts used: 1 of 2.

## Visual QA notes (no defects raised)
Screenshots inspected: `home-hero-1280`, `home-360`, `home-reduced-1280` (poster fallback),
`seatmap-1280`, `checkout-1280`, plus the QA result checks for fallback/no-WebGL/360 px variants
(`.playwright-mcp/qa/shots/`). Hero canvas renders the Blender projector diorama, non-blank and
well framed; fallback poster shows with alt text under reduced motion; RTL alignment, seat-map
legend with icon/pattern cues, VIP row marking, countdown and price formatting read correctly; no
clipped or overlapping text observed at 1280 px or 360 px.

**No other defects found.**


## Security defects

Security review: 2026-12-25 (`docs/cinema-ticket/security-report.md`). Medium+ items needing code changes only.

| ID | Severity | Title | Steps | Expected | Actual | Owner | Status |
|----|----------|-------|-------|----------|--------|-------|--------|
| S1 | medium | Out-of-range integer ids return `500 INTERNAL_ERROR` instead of 400 `VALIDATION_ERROR` | With a registered session: `POST /api/holds` body `{"showtime_id": 1000000000000000000000000000000, "seat_ids": ["R5-S5"]}`; or `GET /api/movies/1000000000000000000000000000000`; or `GET /api/showtimes/1000000000000000000000000000000` (guest OK) | `400 VALIDATION_ERROR` envelope (malformed input), no 500 | `500 {"error":{"code":"INTERNAL_ERROR","message":"Internal server error"}}`; server log: `OverflowError: Python int too large to convert to SQLite INTEGER` | backend-dev | **Fixed & retested PASS** (2026-12-25) |

- S1 evidence: `apps/api/app/schemas.py:70` (`CreateHoldRequest.showtime_id: int`, no upper bound); `apps/api/app/routers/movies.py:20` and `apps/api/app/routers/showtimes.py:15,31` only reject `< 1`. Fix: bound integer ids (e.g. `Field(ge=1, le=2**63 - 1)` or a smaller cap) so FastAPI's validation handler returns the 400 envelope; add regression tests for holds, movie detail and showtime detail.
- Non-blocking hardening notes (S2–S7 in the security report: body size limit, per-IP throttle, security headers, `.gitignore` WAL patterns, `CT_COOKIE_SECURE=1` in production) are tracked in `docs/cinema-ticket/security-report.md`, not as defects.

## Security defect resolution
- **S1** (backend-dev, 2026-12-25): integer ids are now bounded to SQLite's signed 64-bit range —
  `CreateHoldRequest.showtime_id` uses `Field(ge=1, le=2**63-1)` (`app/schemas.py`), and the
  `movie_id` / `showtime_id` path params in `routers/movies.py` and `routers/showtimes.py` return
  `400 VALIDATION_ERROR` for values `< 1` or `> 2**63-1` (max int → `404 NOT_FOUND`, no overflow).
  Regression tests: `test_catalog.py::test_huge_integer_ids_return_400_validation_error`,
  `test_holds.py::test_hold_huge_showtime_id_400_validation_error`. Retest: `uv run pytest -q`
  → 47 passed; live repros return the 400 envelope. Attempts used: 1 of 2.
- **S4** (low, hardening — done with the S1 fix): `app/main.py` now adds `X-Content-Type-Options:
  nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY` and a CSP on every response.
  Coordinator spot-check of the built SPA under the CSP in headless Chromium (software WebGL):
  hero canvas rendered the 3D scene, 0 CSP violations, 0 page errors
  (`.playwright-mcp/qa/check_csp.cjs`, screenshot `csp-hero.png`).
- **S5** (info): `.gitignore` now includes `*.db-wal`, `*.db-shm`, `apps/api/data/`.
- Remaining accepted risks: S2 (body size cap), S3 (per-process login throttle), S6
  (`CT_COOKIE_SECURE=1` is a deploy requirement), S7 (contract-mandated EMAIL_TAKEN).
