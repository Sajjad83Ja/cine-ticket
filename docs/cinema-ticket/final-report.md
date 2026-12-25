# Final report — CineTicket (cinema-ticket)

Date: 2026-12-25 · Branch: `build/cinema-ticket` · Repo: https://github.com/Sajjad83Ja/cine-ticket
Compare: https://github.com/Sajjad83Ja/cine-ticket/compare/main...build/cinema-ticket

## What was built
A Persian (fa-IR), right-to-left cinema ticket booking site with a cinematic dark UI and an
interactive Blender-made 3D hero.

- **Backend — `apps/api`** (Python 3.14, FastAPI, SQLite via stdlib `sqlite3`, no ORM, uv):
  - 14 endpoints under `/api` per the frozen OpenAPI contract v1.0.1: health, catalog
    (movies, movie detail with upcoming showtimes, showtime, seat map), auth
    (register/login/logout/me), holds (create/get/release), pay, bookings (list/get).
  - Double-booking guarantee: every write runs `BEGIN IMMEDIATE` and purges expired locks;
    `seat_locks(showtime_id, seat_id)` PK allows one active hold per seat;
    `booking_seats(showtime_id, seat_id)` PK is the hard "one confirmed booking per seat"
    guard. Conflicts → `409 SEAT_TAKEN` with `conflicting_seats`; 10-thread same-seat race
    yields exactly 1×201 + 9×409.
  - Holds: 600 s TTL, max 6 seats, all-or-nothing, server-side pricing (rows 1–6 standard
    120,000 Toman, rows 7–8 VIP 180,000 Toman), release idempotent.
  - Simulated payment: `simulate_failure` flag → `402 PAYMENT_FAILED` (seats released
    immediately); expired/released → `409 HOLD_EXPIRED`; already paid → `409 HOLD_ALREADY_PAID`;
    showtime already started → `409 SHOWTIME_PAST`; success → confirmed booking + unique ticket
    code `CT-XXXXXX` (secrets, unambiguous alphabet).
  - Accounts: email/password with argon2id, server-side sessions (SHA-256 token hash),
    HttpOnly SameSite=Lax cookie `ct_session` (Secure via `CT_COOKIE_SECURE=1`), login throttle
    (10 failures / 10 min → 429), owner-only resources (others get 404).
  - Idempotent seed (`uv run python -m app.seed`): 80 seats, 6 fictional Persian movies,
    3 days of showtimes (2 slots/day each) in Asia/Tehran stored UTC.
  - Serves the built SPA from `apps/web/dist` with SPA fallback (single origin in production),
    security headers + CSP on every response, uniform error envelope, `Cache-Control: no-store`
    on auth/hold/booking responses, structured logs without secrets.
- **Frontend — `apps/web`** (React 19 + TypeScript + Vite 7, react-router-dom 7, three +
  @react-three/fiber 9 + @react-three/drei 10, GSAP 3, self-hosted Vazirmatn 33.0.3):
  - Pages: Home (hero + movie cards), Movie detail (Jalali weekday dates, showtimes), Seat map
    `/showtimes/:id` (8×10 RTL grid, row 1 nearest the curved screen, seat 1 rightmost, VIP rows
    7–8, four states with color + icon/pattern + legend, keyboard navigation with roving
    tabindex, accessible names for all 80 seats, max 6 with Persian message, summary/total in
    Persian digits and Toman, 5 s polling + focus refresh, resume-hold card, conflict banner),
    Login, Register (`?next=` return), Checkout (live mm:ss countdown from server-corrected
    clock, pay, cancel, expired / failed / already-paid states, aria-live), Confirmation
    (LTR-isolated ticket code, refresh-stable), My tickets, Persian 404.
  - All Persian copy lives in `src/content/fa.ts`; `npm run check:fa` enforces it and checks
    every contract error code is mapped.
  - Hero: Blender-built projector-diorama GLB rendered interactively with R3F (lazy `Hero3D`
    chunk, separate from the main bundle), GSAP entrance motion, pointer parallax; fallback
    poster when WebGL is unavailable, `prefers-reduced-motion: reduce`, or the GLB fails to
    load; canvas does not capture scroll or block the CTA; loop paused off-screen / hidden tab.
  - 6 original SVG posters for the fictional movies.
- **3D assets — `assets/3d`**: `hero.glb` (538,432 B ≈ 0.53 MB, 22,546 triangles, 7 meshes,
  solid-colour Principled materials, no textures/cameras/lights), `hero-poster.webp`
  (1920×1080, 86,232 B), `build_hero.py` (procedural bpy generator, re-runnable), `README.md`
  (dimensions, orientation, framing, lighting, regeneration).

## Execution modes (honest record)
| Stage | Mode | Agents |
|---|---|---|
| Preflight / intake / gates / checkpoints / dashboard | coordinator | — |
| Research + requirements | subagent (sequential) | researcher-requirements |
| Architecture + OpenAPI + task board + test matrix | subagent (sequential) | architect |
| 3D hero (T1) | subagent | 3d-specialist (Blender MCP, live Blender 5.3.1; built in headless `--factory-startup` processes, user's scene untouched) |
| Backend (T2–T10) + Frontend (T11–T16) | **Agent Team** (2 named teammates, parallel, shared task board, direct SendMessage) | backend-dev, frontend-dev |
| QA (test execution) | subagent | qa-tester |
| QA consolidation + D1 retest | coordinator fallback | qa-tester's raw results and scripts on disk; the QA agent route hit repeated upstream API 503s after its test runs completed, so the coordinator inspected screenshots/results and wrote `test-matrix.md` results, `qa-report.md`, `defects.md`; a fresh qa-tester run performed the D1 retest (13/13 PASS) before the same upstream 503s recurred |
| Security review | subagent | security-reviewer |
| Defect fixes D1, S1, S4 | owning teammate resumed | backend-dev |

No fallback was needed for implementation: the Agent Team ran with backend-dev and frontend-dev
(2 active teammates max). Blender MCP was enabled for the 3d-specialist only for T1.

## Gates
- Gate 1 (requirements): first submission requested a change — hero must be an interactive
  Blender GLB shown with R3F + GSAP, rendered still only as fallback. Revised to v1.1, approved.
- Gate 2 (architecture + API contract v1.0.0): approved and frozen.
- Contract v1.0.1: additive clarification only (documented `SHOWTIME_PAST` on pay for defect D1).
- Deploy gate: asked once after QA + security pass; see state/deploy record.

## Test results
- Backend pytest: **47 passed** (`cd apps/api && uv run pytest -q -p no:warnings`), including
  auth, catalog, seat-map states, hold TTL boundary, max 6, all-or-nothing conflicts, release
  idempotency, pay success/failure/expired/already-paid/past-start, ownership 401/404, ticket
  code format/uniqueness, direct-SQL duplicate `booking_seats` `IntegrityError` (AC-43),
  release/expire/fail re-booking (AC-44), 10-thread same-seat hold race (AC-41), concurrent pay
  races (AC-42), huge-integer id validation, security headers.
- Frontend: `npm run typecheck` clean, `npm run check:fa` ok, `npm run build` ok — `index` JS
  408 kB (gzip 131 kB), lazy `Hero3D` chunk 1,016 kB (gzip 281 kB), CSS 36 kB.
- QA (qa-tester, Chromium headless 1280 px + 360 px, single-origin seeded server): 194 checks
  in the first pass — **193 PASS / 1 FAIL (D1)**; D1 retest 13/13 PASS; visual QA of desktop and
  mobile screenshots clean (hero 3D non-blank and framed, reduced-motion/no-WebGL/GLB-failure
  fallbacks show the poster, RTL alignment, legend cues, no clipping/overflow).
- Security (security-reviewer): **PASS WITH NOTES** — no critical/high. S1 (medium: oversized
  integer ids → 500) fixed and retested; S4 (security headers + CSP) fixed and spot-checked by
  the coordinator under headless Chromium with software WebGL (3D hero rendered, 0 CSP
  violations, 0 page errors); S5 `.gitignore` WAL patterns added. Accepted risks: S2 body size
  cap, S3 per-process login throttle, S6 `CT_COOKIE_SECURE=1` required in production, S7
  contract-mandated `EMAIL_TAKEN`.
- Defects: D1 (high, fixed, 1/2 attempts), S1 (medium, fixed, 1/2 attempts). No open defects.

## Run commands
Backend (dev):
```bash
cd apps/api
uv sync
uv run python -m app.seed
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Frontend (dev, separate terminal; Vite proxies `/api` to 127.0.0.1:8000):
```bash
cd apps/web
npm install
npm run dev          # http://localhost:5173
```
Production single origin (API serves `apps/web/dist`):
```bash
cd apps/web && npm install && npm run build
cd ../api && uv sync && uv run python -m app.seed
CT_COOKIE_SECURE=0 uv run uvicorn app.main:app --host 127.0.0.1 --port 8000   # http://127.0.0.1:8000
```
Tests: `cd apps/api && uv run pytest -q -p no:warnings` · `cd apps/web && npm run typecheck && npm run check:fa && npm run build`.

## Key docs
`docs/cinema-ticket/{intake,research-notes,requirements,architecture,task-board,test-matrix,qa-report,defects,security-report,final-report}.md`
· `api/cinema-ticket/openapi.yaml` (v1.0.1) · `apps/api/README.md` · `assets/3d/README.md`.

## Remaining risks / not verified
- Firefox and Safari rendering not tested (Chromium only); automated contrast measurement (axe)
  not run; runtime measurement of the hero render-loop pause not taken (code-reviewed).
- Login throttle is per-email, per-process, in-memory (no shared store); no request body size
  cap; account enumeration via `EMAIL_TAKEN` (contract-mandated).
- Production deploy must set `CT_COOKIE_SECURE=1` behind HTTPS and put a TLS terminator in front
  (HSTS belongs there).
- Single-process SQLite design: fine for the MVP target (50 concurrent browsers, one hall);
  not sized for multi-worker or multi-cinema.
- The hero GLB uses translucent emissive beam cones; `depthWrite=false` is set in R3F — other
  viewers may show minor sorting artifacts.
- Live Blender scene: the 3d-specialist built in headless processes and did not reset or save
  the user's scene; a few unused orphan datablocks (`probe`, `volprobe`, `CompProbe`) were left
  in the unsaved default scene.

## Deploy (approved by the user 2026-12-25)
- Live URL: https://cine-ticket.nyc.boxd.sh · deployed commit `3e2d970` on `build/cinema-ticket`.
- boxd machine `cine-ticket` (nyc region, 1 vCPU / 4 GiB, auto-standby 600 s); existing machines untouched.
- Service: systemd user unit `cineticket.service` (enabled, linger on, Restart=always) running
  `uvicorn app.main:app --host 0.0.0.0 --port 8000` behind the boxd HTTPS subdomain proxy
  (0.0.0.0 bind is required for the proxy path; no firewall on the VM, app code unchanged).
- Env: `CT_COOKIE_SECURE=1`, `CT_DB_PATH=/home/boxd/cine-ticket/apps/api/data/cineticket.db`,
  `CT_WEB_DIST=/home/boxd/cine-ticket/apps/web/dist`. DB is persistent and gitignored; seeded
  state after smoke cleanup: 0 users, 6 movies, 36 showtimes, 80 seats.
- Live smoke (HTTPS): `/api/health` 200, `/` 200 `lang=fa dir=rtl` with CSP/HSTS/XFO headers,
  `/api/movies` 200 (6), assets/hero.glb/posters/fonts 200, register 201 with
  `Secure; HttpOnly; SameSite=Lax` cookie, hold 201 (600 s TTL), pay 201 with `CT-` ticket code,
  `/api/bookings` lists it, seats become sold, re-pay 409 `HOLD_ALREADY_PAID`, bad login 401.
  Coordinator re-verified health 200, home 200, 6 movies and security headers on the live URL.
- Restart / logs: `boxd machine exec cine-ticket -- 'systemctl --user restart cineticket.service'`
  · `boxd machine exec cine-ticket -- 'journalctl --user -u cineticket.service -n 100'`.
- Rollback: fresh machine, no previous release. To move to another commit: in
  `/home/boxd/cine-ticket` checkout the commit, `npm ci && npm run build` in `apps/web`,
  `uv sync` + `uv run python -m app.seed` in `apps/api`, restart the unit. To take it down:
  `systemctl --user stop cineticket.service` and `boxd machine stop cine-ticket` (do not destroy
  without separate approval).
- Caveat: after 10 min idle the machine enters auto-standby; a real browser wakes it normally,
  while a plain `curl` from a non-browser may receive the org's browser check on the waking request.
