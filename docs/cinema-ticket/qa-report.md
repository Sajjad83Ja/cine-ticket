# QA report — CineTicket (cinema-ticket)

Date: 2026-12-24 / 2026-12-25. Tester: qa-tester subagent (test execution), consolidation and D1
retest completed with coordinator support after repeated upstream API 503s on the QA agent route.
Verdict: **PASS** — all 47 acceptance criteria verified; 1 high defect found, fixed, and retested.

## Environment
- Windows 11, Git Bash; Python 3.14.7 (`uv` venv in `apps/api`); Node 24.21 / npm 12.2 (`apps/web`).
- Server: `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000` serving `apps/web/dist` +
  `/api` single-origin; seeded SQLite DB (`uv run python -m app.seed`: 80 seats, 6 movies,
  36 showtimes). Browser: Chromium headless via Playwright (desktop 1280 px and mobile 360 px).

## Commands run
- `cd apps/api && uv run pytest -q -p no:warnings` → **44 passed** after the D1 fix, then **47 passed**
  after the security fixes (S1 regression tests + security-headers test).
- `cd apps/web && npm run typecheck` → clean; `npm run check:fa` → ok; `npm run build` → ok
  (`index` JS 408 kB / gzip 131 kB; lazy `Hero3D` chunk 1,016 kB / gzip 281 kB; CSS 36 kB).
- `.playwright-mcp/qa/api_checks.py` (live HTTP + DB checks) → 83 PASS / 1 FAIL (D1).
- `.playwright-mcp/qa/e2e_catalog_hero.cjs` (browser: catalog, hero, fallbacks, 360 px) → 48 PASS.
- `.playwright-mcp/qa/e2e_flows.cjs` (browser: seat map, auth, checkout, expiry, failure, tickets) → 58 PASS.
- `.playwright-mcp/qa/empty_state.cjs` (empty DB) → 4 PASS.
- `.playwright-mcp/qa/retest_d1.py` (after fix) → 13 PASS / 0 FAIL.

Totals: initial **193 PASS / 1 FAIL** (194 checks) + retest 13/13 PASS + pytest 47/47.
Security review (separate stage) found S1 (medium) and S4/S5 (low/info), all fixed and re-verified.

## Coverage highlights
- Seat-map RTL: 80 seats, row 1 nearest the screen, seat 1 rightmost; four states with color +
  glyph/pattern + legend; VIP rows 7–8; keyboard arrows/Enter/Space with roving tabindex;
  accessible names for all 80 seats; 5 s polling (measured 5,050 ms) + focus refresh (244 ms).
- Hold / payment: TTL exactly 600 s; all-or-nothing conflicts (409 `SEAT_TAKEN` with
  `conflicting_seats`); max 6 (UI message + 409 `HOLD_LIMIT_EXCEEDED`); cancel; expiry at 00:00
  with Persian expired state; simulated failure 402 releases seats and allows retry; expired →
  `HOLD_EXPIRED`; already paid → `HOLD_ALREADY_PAID`; ticket code `CT-XXXXXX` LTR-isolated,
  50/50 unique; owner-only confirmation (404 for others); my tickets newest first.
- Auth: register validation, `EMAIL_TAKEN`, generic login error with equalized responses, logout
  invalidates session, argon2id hashes with distinct salts, 10 failed logins → 429 `RATE_LIMITED`.
- Concurrency: 10-thread same-seat hold race → 1×201 + 9×409, one lock row; concurrent pay on
  different seats both 201; same-seat race → one 201, one 409, one `booking_seats` row; direct
  duplicate `booking_seats` insert raises `IntegrityError` (AC-43).
- Hero: R3F canvas with `role="img"` label; GLB served (538,432 B, 22,546 tris); poster fallback
  (86,232 B WebP) shown under reduced motion, blocked GLB, and no-WebGL; GSAP entrance plays and
  is disabled under reduced motion (content opacity 1 immediately); CTA clickable, canvas does
  not capture scroll (scrollY 600 after wheel over canvas); 360 px layout without overflow; LCP
  2,332 ms; API read p95 16.3 ms.

## Defects
- **D1 (high, backend-dev)** — paying an active hold after its showtime started returned 201
  instead of 409 `SHOWTIME_PAST`. Contract clarified additively (v1.0.1), fixed in
  `apps/api/app/services/payments.py`, regression test added, retested PASS. See `defects.md`.
- No other defects. Visual QA notes are in `defects.md`.

## Screenshots
`.playwright-mcp/qa/shots/` (gitignored): home 1280/360, hero canvas, reduced-motion and
fallback variants, movie detail 1280/360/404, seat map 1280/360/selected/limit/seat-taken,
checkout 1280/360/expired/failed, confirmation 1280/360/other-user-404, login/register
1280/360/error/duplicate, tickets 1280/360/empty, home empty.

## NOT TESTED / residual risks
- Firefox and Safari rendering (Chromium only).
- Automated contrast measurement (axe); contrast was designed to >= 4.5:1 tokens and inspected.
- Runtime measurement that the hero render loop pauses off-screen / on hidden tab (implemented
  with `frameloop="demand"` + IntersectionObserver + visibility listener; verified by review).
- Login throttle is per-process in-memory (documented; fine for single-process MVP).
