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
