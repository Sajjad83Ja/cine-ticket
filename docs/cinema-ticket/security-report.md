# Security review — CineTicket (cinema-ticket)

Date: 2026-12-25 · Reviewer: security-reviewer specialist · Scope: MVP (apps/api, apps/web, contract v1.0.1)

## Scope & method
- Read: `apps/api/app/{security,config,main,errors,logs,deps,schemas,db}.py`, `schema.sql`,
  `routers/{auth,movies,showtimes,holds,bookings}.py`, `services/{auth,holds,payments,catalog}.py`,
  `apps/web/src/lib/{api.ts,auth.tsx}`, `package.json`, `vite.config.ts`, `index.html`, `.gitignore`,
  `apps/api/pyproject.toml` + `uv.lock`, `apps/web/package-lock.json`, QA log `.playwright-mcp/qa/retest_server.log`.
- Commands: `python orchestrator/secret_scan.py <127 source files>` → clean; `npm audit --omit=dev` → 0 vulns;
  `uv.lock`/`package-lock.json` version extraction; targeted greps (dangerous DOM sinks, storage, external URLs,
  SQL f-strings, `log_event` call sites); live probe against a throwaway server (`uvicorn` on 127.0.0.1:8765,
  temp DB `CT_DB_PATH`, stopped and deleted after) covering cookie flags, CSRF, IDOR, validation, injection,
  traversal, headers, timing, throttle, oversized input. No app code edited; no git commands run.

## Findings

| ID | Severity | Title | Evidence | Status |
|----|----------|-------|----------|--------|
| S1 | medium | Oversized integer ids hit SQLite `OverflowError` → `500 INTERNAL_ERROR` instead of 400 `VALIDATION_ERROR` | `apps/api/app/schemas.py:70` (`showtime_id: int`, no upper bound); `apps/api/app/routers/movies.py:20`, `routers/showtimes.py:15,31` only check `< 1`; caught by generic handler `main.py:77-81`. Live: `POST /api/holds {"showtime_id": 10**30, "seat_ids":["R5-S5"]}`, `GET /api/movies/10**30`, `GET /api/showtimes/10**30` → `500 {"error":{"code":"INTERNAL_ERROR"}}`; server log shows `OverflowError: Python int too large to convert to SQLite INTEGER`. No stack trace in response, but contract says malformed ids are 400. | **fixed & retested** (2026-12-25, defect S1, backend-dev) |
| S2 | low | No request body size limit (2 MB bodies fully read/parsed) | `apps/api/app/routers/holds.py:60-70` reads `await request.body()` unbounded; FastAPI JSON routes likewise. Live: 2 MB `POST /api/holds/{id}/pay` → 201. Memory/CPU DoS only; single-origin MVP. | accepted-risk (hardening) |
| S3 | low | Login throttle is per-email, per-process, in-memory; enables targeted lockout; map grows per distinct email; register/holds/pay unthrottled | `apps/api/app/security.py:48-80`, `services/auth.py:53-61`. Live: 10 failures → `429 RATE_LIMITED` (retry 599 s) for that email only; another email still logs in. Locks a victim's email for 10 min; resets on restart / per worker. | accepted-risk (hardening) |
| S4 | low | Missing HTTP security headers (`X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`/CSP `frame-ancestors`, CSP) | `apps/api/app/main.py:83-91` only adds CSRF content-type check; live responses on `/`, `/favicon.svg`, `/api/*` carry none of the above. Clickjacking/MIME-sniffing exposure only. | **fixed** (2026-12-25, with S1 fix: headers + CSP middleware) |
| S5 | info | `.gitignore` lacks `*.db-wal`, `*.db-shm`, `apps/api/data/` while WAL mode is on | `apps/api/app/db.py:39` (`PRAGMA journal_mode = WAL`), `.gitignore:21-23` (`*.db` only). WAL holds password/session hashes; `orchestrator/checkpoint.py:42` stages explicit paths so risk is low, but add the patterns. | **fixed** (2026-12-25: patterns added to `.gitignore`) |
| S6 | info | `CT_COOKIE_SECURE` defaults to `0` | `apps/api/app/config.py:27`; documented in `apps/api/README.md:28`. Production HTTPS deploy must set `CT_COOKIE_SECURE=1` (verified: cookie gets `; Secure` only then). | accepted-risk (deploy requirement) |
| S7 | info | Account enumeration via `POST /api/auth/register` → `409 EMAIL_TAKEN` | `apps/api/app/services/auth.py:43-45`; live verified. Contract-mandated (OpenAPI), standard UX trade-off; login itself is generic and timing-equalized. | accepted-risk |

## Hardening recommendations (non-blocking)
- S2: cap bodies (e.g. middleware rejecting `Content-Length` > 64 KB on `/api/*`, or read with a limit in `_read_pay_body`).
- S3: add a per-IP throttle on `/api/auth/login`, `/api/auth/register`, `/api/holds` and prune idle throttle keys; move to shared store if multi-worker.
- S4: add a small middleware in `main.py` setting `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`,
  `X-Frame-Options: DENY` (or CSP `frame-ancestors 'none'`), and a restrictive CSP (`default-src 'self'`; note the R3F
  hero may need `'unsafe-inline'` for styles / blob workers — test before enabling); add `Strict-Transport-Security` at the TLS terminator.
- S5: add `*.db-wal`, `*.db-shm`, `apps/api/data/` to `.gitignore`.
- S6: add a startup warning/log when `CT_COOKIE_SECURE=0` and note it in deploy checklist.
- Periodically delete expired rows from `sessions` (expiry is enforced in `deps.py:22`, so no auth impact).

## Checklist verification (passing items)
- **Passwords**: argon2id explicit params `t=3, m=65536, p=4, hash_len=32, salt_len=16` (`security.py:13`); DB hash verified `$argon2id$v=19$m=65536,t=3,p=4$`, len 97. Length 8–128 enforced (`schemas.py:38`).
- **Sessions**: `secrets.token_urlsafe(32)` (256-bit), only SHA-256 hex stored (`sessions` has no raw token column; verified 64-hex); cookie `HttpOnly; SameSite=lax; Path=/; Max-Age=604800`, `Secure` when `CT_COOKIE_SECURE=1` (`routers/auth.py:14-24`); expiry checked on every request (`deps.py:22`); logout deletes session row and clears cookie (live: `/me` → 401 after logout).
- **Login**: generic `INVALID_CREDENTIALS` for unknown email vs wrong password (live identical); timing equalized via dummy hash (median 0.156 s unknown vs 0.155 s known); 429 with `retry_after_seconds` after 10 failures.
- **Authz / IDOR**: `get_hold`, `release_hold`, `pay_hold` filter `user_id = ?` (`holds.py:119,128`, `payments.py:62`); `get_booking`/`list_bookings` filter `b.user_id = ?` (`payments.py:172,180`). Live: user B on A's hold GET/DELETE/pay → 404; on A's booking → 404; guest → 401; B's `/api/bookings` empty.
- **Injection / validation**: all SQL parameterized; only f-strings are `IN ({marks})` placeholders (`holds.py:77-78,85-87`, `payments.py:145-149`). `hold_id` 32-hex regex (`holds.py:17-22`), seat ids regex `^R[1-8]-S([1-9]|10)$` + uniqueness + 1..6 (`schemas.py:7`, `holds.py:48-63`). Live: SQLi seat id → 400; dup/empty seats → 400; >6 → 409 `HOLD_LIMIT_EXCEEDED`; bad hold id → 400; non-int movie id → 400; `simulate_failure` strict bool (`holds.py:85-86`; `"false"` → 400); malformed/non-object JSON on pay → 400 envelope; unknown JSON fields ignored (`extra="ignore"`, no mass assignment — `is_admin` not accepted).
- **Business logic**: price/total ignored from client and recomputed from `seats` rows (`holds.py:78-94`; live sent `price:1,total:1` → total 120000); hold TTL server-side (600 s); past showtime hold → 409 `SHOWTIME_PAST` (live on injected 2020 showtime); pay-after-start 409 (D1 fix present in `payments.py:82-88`); paid hold cannot be paid/released again (409 `HOLD_ALREADY_PAID`); failed payment releases seats and re-hold works (live 402 → seat free); seat held by another → 409 `SEAT_TAKEN`; double-booking guarded by PK `booking_seats(showtime_id, seat_id)`, `seat_locks(showtime_id, seat_id)`, `bookings.hold_id UNIQUE`, ticket_code UNIQUE with 8 retries; `BEGIN IMMEDIATE` on all writes (`db.py:61-74`, `payments.py:56`); `IntegrityError` mapped to 409/500-not-leaked (`holds.py:104-111`, `payments.py:128-153`). Ticket code: 6 chars from 32-symbol alphabet (30 bits), display-only, not an auth/lookup secret.
- **Errors / info leak**: uniform `{error:{code,message,details}}`; validation 422 → 400 envelope (`main.py:59-67`; live `"display_name is invalid"`); unknown `/api/*` → JSON 404 (`main.py:103-106`; live `/api/nope`, `/api`, `/api/`); no debug mode (`uvicorn.run` only under `__main__`, `main.py:124-127`); 500 body is generic, stack trace stays server-side only; `Cache-Control: no-store` on `/me`, register/login/logout, hold create/get/release/pay, bookings list/get (live verified).
- **CSRF**: no CORS middleware (same-origin only); mutating `/api/*` requests with a body must be `application/json` (`main.py:83-91`; live form login → 400); `SameSite=Lax` blocks cross-site cookie on POST/DELETE; frontend always sends JSON (`api.ts:64-68`).
- **Logging**: structured events only; call sites log `user_id`/`hold_id`/`booking_id`/masked email (`a***@example.com`, `logs.py:20-22`); no passwords/tokens/cookies/full emails in code paths or in the QA uvicorn log sample (only request lines + event JSON; raw hold/booking ids in URL are not secrets).
- **Static serving**: SPA fallback resolves under `dist` root and requires `root in candidate.parents` (`main.py:103-116`); no directory listing. Live traversal attempts (`/..%2f..%2fapps%2fapi%2fpyproject.toml`, `/%2e%2e/...`, `/assets/../index.html`, `..%5c`) all returned the SPA `index.html` (200), never a file outside `dist`; no `.map` files in `dist`.
- **Frontend**: no `dangerouslySetInnerHTML`/`innerHTML`/`eval`/`new Function`; API errors rendered only via `code → fa.errors` map (`api.ts:40-46`, `userMessage`), raw `message` never shown; no `localStorage`/`sessionStorage`/`document.cookie` use; no external URLs/CDNs in `src` or built CSS/HTML; no `target="_blank"`; fetch uses `credentials: 'same-origin'` and `cache: 'no-store'`; `safeNext` blocks open redirects (`auth.tsx:87-91`).
- **Dependencies / secrets**: API — fastapi 0.168.4, uvicorn 0.58.0, pydantic 2.14.4, argon2-cffi 25.1.0, starlette 1.11.2 (current, non-typosquatted, pinned in `uv.lock`). Web — react 19.3.1, react-router-dom 7.18.8, three 0.180.0, @react-three/fiber 9.8.2, drei 10.7.9, gsap 3.15.1, vite 7.3.8, vazirmatn 33.0.3; `npm audit --omit=dev` → 0 vulnerabilities (187 packages). `secret_scan.py` on 127 source/doc files → clean; no `.env*` files present; `.gitignore` covers `.env`, `*.db`, `node_modules/`, `dist/`, `.venv/`, `*.pem/*.key`.
- **Config**: no hardcoded secrets; `CT_DB_PATH`, `CT_COOKIE_SECURE`, `CT_WEB_DIST` from env with documented defaults (`config.py:24-29`, `apps/api/README.md:27-29`); seed contains only catalog data (no seeded users/passwords).

## Verdict
**PASS WITH NOTES.** (Post-review update 2026-12-25: S1 and S4 fixed and retested — 47 tests pass, SPA renders under CSP with the WebGL hero; S5 fixed in `.gitignore`.) No critical/high issues; authn, authz/IDOR, injection, pricing, double-booking, CSRF, traversal and logging all held up under code review and live probing.
- Must fix before deploy: **S1** (medium, backend-dev) — reject out-of-range integer ids with 400 `VALIDATION_ERROR` (cap `showtime_id`/`movie_id`/`showtime_id` path params, e.g. `le=2**63-1` or `le=1_000_000_000`).
- Deploy requirement: set `CT_COOKIE_SECURE=1` behind HTTPS (S6).
- Remaining (non-blocking): S2 body limit, S3 throttle/pruning. (S4 headers and S5 `.gitignore` were applied on 2026-12-25.)
