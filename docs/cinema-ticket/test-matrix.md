# Test matrix — CineTicket (cinema-ticket)

Contract: `api/cinema-ticket/openapi.yaml` v1.0.0. Design: `docs/cinema-ticket/architecture.md`.
Test types: **api** (pytest against `apps/api` with a temp SQLite DB), **unit** (frontend logic or
small pure checks), **e2e** (browser, Playwright MCP, single-origin server with seeded data),
**manual** (human/QA inspection or measurement). Result column is filled by QA/coordinator after
execution; values: pass / fail / blocked. Empty = not run.

| Req | Criterion | Test type | Steps | Expected | Result |
|-----|-----------|-----------|-------|----------|--------|
| AC-01 | Home lists movies as cards | e2e | Seed; open `/` | 6 cards, each shows poster, Persian title, genre, duration (min), rating out of 5 | |
| AC-02 | Persian RTL page | e2e + unit | Open `/`; inspect `document.documentElement` | `lang="fa"`, `dir="rtl"`; all visible copy Persian | |
| AC-03 | Card opens detail; unknown id shows not-found | e2e | Click a card; then open `/movies/999999` | Detail page opens; unknown id renders Persian not-found state, no console error | |
| AC-04 | Empty movie list state | e2e | Run against a DB with no movies (temp DB) | Persian empty state rendered, no crash | |
| AC-05 | Detail shows all fields | api + e2e | `GET /api/movies/1`; open `/movies/1` | title, synopsis, director, cast, genre, duration, rating, poster present | |
| AC-06 | Detail lists upcoming showtimes | api + e2e | `GET /api/movies/1`; open detail | `upcoming_showtimes` ascending, `is_past=false`; UI shows weekday + Jalali date, start time, hall, price range | |
| AC-07 | Primary CTA to seat map | e2e | Open detail; activate primary CTA on a showtime | Navigates to `/showtimes/{id}` | |
| AC-08 | Showtimes grouped by date, chronological, past not bookable | api + e2e | `GET /api/movies/1` after inserting a past showtime; open detail | Past showtime excluded from `upcoming_showtimes`; UI groups by weekday + Jalali date, ascending; past slot not clickable/listed | |
| AC-09 | Showtime shows time, hall, availability count | api + e2e | `GET /api/movies/1`; open detail | Fields `starts_at`, `hall`, `available_seats` returned and rendered with Persian digits | |
| AC-10 | Selecting showtime opens seat map | e2e | Click a showtime | Navigates to `/showtimes/{id}`, seat map loads | |
| AC-11 | Seat map screen indicator, 8x10 RTL, row 1 nearest screen | e2e | Open seat map | Screen indicator at front; 80 seats; row 1 nearest screen; row order right-to-left | |
| AC-12 | Four states, distinct color + non-color cue + legend | e2e + manual | Make one available/held/sold/selected seat; inspect | Each state has distinct color, icon/pattern cue, and legend entry; contrast check 4.5:1 | |
| AC-13 | VIP rows marked with price | e2e | Open seat map | Rows 7-8 marked VIP and show 180,000 Toman; rows 1-6 show 120,000 | |
| AC-14 | 5 s polling + focus refresh | e2e | Open seat map in user A; user B holds a seat via API; wait <= 5 s; repeat after tab blur/focus | Seat changes to held without reload; focus triggers immediate refresh | |
| AC-15 | Keyboard operable; accessible names | e2e + manual | Tab into grid; arrows move; Enter/Space toggles; inspect ARIA | Full keyboard operation; each seat name includes row, seat number, tier, price, state | |
| AC-16 | 360 px no horizontal scroll | e2e | Viewport 360x740, open seat map | No horizontal page scroll; all seats reachable | |
| AC-17 | Select/deselect; held/sold not selectable | e2e | Click available seat twice; click held and sold seats | Toggles selected/available; held/sold clicks change nothing | |
| AC-18 | 7th seat blocked with Persian limit message | unit + e2e | Select 6 seats, attempt 7th | Selection stays 6; Persian message states limit 6 | |
| AC-19 | Summary labels, tier/price, total in Persian digits | unit + e2e | Select 1 standard + 1 VIP; call `format` helpers | Panel shows labels, tiers, prices, total "۳۰۰٬۰۰۰ تومان"; unit matches R3/R4 | |
| AC-20 | Guest continue -> login -> same showtime, no hold | e2e + api | Guest selects seats, clicks continue; logs in | Redirected to `/login?next=/showtimes/{id}`, returned to same showtime; no hold created; `POST /api/holds` without cookie is 401 UNAUTHENTICATED | |
| AC-21 | All-or-nothing hold; conflict -> 409 SEAT_TAKEN | api + e2e | User B holds R7-S2; user A posts hold for [R3-S7, R7-S2] | 409 SEAT_TAKEN `details.conflicting_seats=["R7-S2"]`; R3-S7 still available; UI shows Persian seat-taken message and refreshes map | |
| AC-22 | expires_at = created_at + 600 s; countdown mm:ss Persian | api + unit + e2e | `POST /api/holds`; check timestamps; open checkout | Difference exactly 600 s; countdown ticks in Persian digits mm:ss | |
| AC-23 | Expired hold rejected; UI "hold expired" returns to map, seats free | api + e2e | Backdate hold `expires_at`; `POST /pay`; in UI let countdown reach 00:00 | 409 HOLD_EXPIRED; UI shows Persian expired message and returns to seat map; seats show available | |
| AC-24 | Cancel hold frees seats; no duplicate hold of same seats | api | `DELETE /api/holds/{id}`; `GET /seats`; second `POST /api/holds` same seats by same user while active | Seats available immediately after release and `status=released`; while active, same user re-hold returns 409 SEAT_TAKEN; repeated DELETE returns 200 | |
| AC-25 | Checkout shows seats, breakdown, total, countdown, pay; no card fields | e2e + manual | Create hold; open `/checkout/{holdId}` | All listed items present; no card number/CVC inputs anywhere | |
| AC-26 | Payment succeeds atomically, converts hold to booking | api | `POST /api/holds/{id}/pay` `{}` | 201 Booking; hold `paid`; `seat_locks` rows for hold gone; `booking_seats` rows exist; total matches | |
| AC-27 | Deterministic failure flag; default success | api | Pay with `{simulate_failure:true}`, with `{}`, with no body, with `{simulate_failure:"yes"}` | 402 / 201 / 201 / 400 VALIDATION_ERROR respectively | |
| AC-28 | Failure releases holds; no booking; map shows available | api + e2e | Pay with `simulate_failure:true`; `GET /seats`; `GET /api/bookings` | 402 PAYMENT_FAILED with `released_seats`; seats `available`; no new booking or ticket code | |
| AC-29 | UI failure message + return + retry | e2e | Trigger failure in checkout; follow action; rebook same seats | Persian failure message, return to seat map, seats selectable, new hold/pay succeeds | |
| AC-30 | Pay expired -> error, nothing else released; pay paid -> idempotent rejection | api | (a) backdate hold, pay; (b) pay a paid hold again | (a) 409 HOLD_EXPIRED, other holds untouched; (b) 409 HOLD_ALREADY_PAID with existing `booking_id`, booking count unchanged | |
| AC-31 | Confirmation page fields + LTR-isolated ticket code | api + e2e | Pay; open `/bookings/{id}` | Shows movie, hall, weekday + Jalali date/time, seats, total; ticket code matches `^CT-[A-HJ-NP-Z2-9]{6}$` in `<bdi dir="ltr">` | |
| AC-32 | Ticket codes unique; owner-only confirmation | api + e2e | Create 50 bookings (script); user B opens user A's `/bookings/{id}` and API | All codes unique; user B gets 404 NOT_FOUND (page Persian not-found) | |
| AC-33 | Refresh confirmation shows same booking | e2e | Reload `/bookings/{id}` twice | Same booking id and ticket code; no new booking | |
| AC-34 | My tickets newest first with fields | api + e2e | Two bookings; `GET /api/bookings`; open `/tickets` | Ordered newest first (created_at DESC); each row shows movie, date/time, seats, total, code | |
| AC-35 | Other user's bookings never shown; empty state | api + e2e | User with no bookings opens `/tickets`; compare two users' lists | Empty Persian state; lists disjoint (only own bookings) | |
| AC-36 | Logged-out My tickets redirects to login | e2e | Logged out, open `/tickets` | Redirected to `/login?next=/tickets`; after login lands on tickets | |
| AC-37 | Register validation; duplicate email error; auto-login | api + e2e | Register short password, bad email, then valid; register same email again | 400 VALIDATION_ERROR; 201 + cookie set + logged in UI; second -> 409 EMAIL_TAKEN with Persian UI error | |
| AC-38 | Login wrong credentials generic error | api + e2e | Wrong password for existing email; unknown email | Both 401 INVALID_CREDENTIALS with identical message; UI shows one generic Persian error | |
| AC-39 | Logout invalidates server session | api + e2e | Login, logout, reuse old cookie for `/api/auth/me`, `/api/holds`, `/api/bookings`; visit `/tickets` | 204 + cookie cleared; old cookie gets 401 UNAUTHENTICATED; `/tickets` redirects to login | |
| AC-40 | Passwords salted hash only | api + manual | Inspect `users.password_hash` after register; grep logs for password/token | argon2id PHC string with per-user salt; plaintext absent from DB and logs | |
| AC-41 | N>=10 concurrent holds same seat: exactly 1 wins | api | 10 threads `POST /api/holds` [R3-S7] same showtime | Exactly one 201; nine 409 SEAT_TAKEN; no 500; one `seat_locks` row | |
| AC-42 | Concurrent pay: different seats both succeed; same-seat race one wins | api | (a) 2 users pay holds on different seats in threads; (b) expire a hold, re-hold by user B, race user A pay (stale) vs user B pay | (a) both 201; (b) exactly one 201 confirmed, other 409 (HOLD_EXPIRED or SEAT_TAKEN), one `booking_seats` row | |
| AC-43 | Direct DB duplicate confirmed booking fails at constraint | api | Insert into `booking_seats` same (showtime_id, seat_id) as an existing booking | `sqlite3.IntegrityError` raised by PK constraint | |
| AC-44 | Constraint covers confirmed only; released/expired/failed holds don't block | api | For each of release, expiry, failed pay: re-hold and pay the same seat | Re-hold 201 and pay 201; seat becomes sold; new booking row created | |
| AC-45 | R3F canvas with GLB + accessible label; fallback on no WebGL / reduced motion / GLB error | e2e + manual | Load `/`; check canvas + aria-label; block `hero.glb`; disable WebGL; set reduced motion | Canvas renders GLB interactively with label; each failure condition swaps in fallback poster `<img>` with alt | |
| AC-46 | GSAP entrance motion; reduced motion disables all motion, fallback still, content immediately visible | e2e + manual | Load `/`; repeat with `prefers-reduced-motion: reduce` (emulate) | Entrance animation plays; under reduced motion no animation, poster shown, headline/CTA visible at once | |
| AC-47 | Asset budgets, alt text, 360 px usable, canvas non-blocking | manual + unit | Check GLB <= 3 MB and <= 200k tris; poster <= 400 KB; script for sizes; viewport 360 px; scroll and click CTA over/next to hero | Budgets met; poster has alt; no horizontal scroll; page scrolls; headline/CTA clickable | |

## NFR / cross-cutting checks (run in T10, T16, T17)

| Req | Check | Test type | Steps | Expected | Result |
|-----|-------|-----------|-------|----------|--------|
| NFR-01/05 | RTL layout 360 and 1280 px, Chrome + Firefox | manual | Open home, detail, seat map, checkout, tickets | No clipped/reversed text, no horizontal scroll | |
| NFR-02 | Vazirmatn self-hosted woff2, OFL notice, no CDN | manual | Inspect network + dist | Fonts served locally; license file present; no external font request | |
| NFR-03 | Persian digits, Toman, Jalali dates, UTC storage | api + unit | Check API timestamps end with Z; inspect UI dates/times | Stored/returned UTC; displayed Asia/Tehran via `fa-IR` | |
| NFR-06 | Keyboard, focus, contrast, aria-live, labels | manual | Keyboard-only pass on forms, seat map, checkout | Focus visible; errors/expiry announced; inputs labeled | |
| NFR-08 | API read p95 <= 300 ms; seat map interactive <= 1 s | manual | Time 50 sequential `GET /seats`; load seat map | p95 <= 300 ms; usable within 1 s | |
| NFR-10/11/12 | Hashing, session cookie flags, authz | api + manual | Inspect `Set-Cookie`; call owner-only endpoints as other user/guest | HttpOnly, SameSite=Lax (+Secure in prod), token opaque; guest 401, other user 404 | |
| NFR-13/14 | Validation, BEGIN IMMEDIATE, conflicts are 409 not 500 | api | Fuzz bodies, seat ids, seat counts; rerun T10 concurrency tests | Correct 400/409 codes; no 500 in logs | |
| NFR-16 | Structured logs without secrets | manual | Trigger register/login/hold/pay/conflict; inspect logs | Events logged; no password, token, or full email | |
| NFR-17 | Tests pass; typecheck + production build | manual | `uv run pytest -q`; `npm run typecheck`; `npm run build` | All green; `apps/web/dist` produced; three.js in separate lazy chunk | |
| NFR-19 | Hero lazy chunk, loop paused off-screen/hidden, no scroll/click capture, 360 px safe | manual + e2e | Inspect network chunks; hide tab; scroll over hero; click CTA; 360 px | 3D loads in its own chunk; loop pauses; scroll/click work; no overflow | |
