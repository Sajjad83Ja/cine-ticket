# Intake — CineTicket (Persian RTL cinema ticket booking)

Date: 2026-12-24
Repository: https://github.com/Sajjad83Ja/cine-ticket.git
Branch: build/cinema-ticket

## Request (restated)
Build a Persian (fa-IR), right-to-left cinema ticket booking website with a
cinematic dark UI and a Blender-made 3D hero. Visitors browse movies and
showtimes, pick seats on an interactive seat map, and complete a booking
without any seat being double-booked.

## Clarifying answers (from the user)
| Topic | Answer |
|---|---|
| Stack | FastAPI (Python) in `apps/api` + SQLite for atomic seat locking; React + TypeScript + Vite in `apps/web` |
| Payment | Simulated payment gateway step (succeeds by default, can be forced to fail in tests); no real money, no external keys |
| Accounts | Email/password accounts: registration, login, sessions, and a "my tickets" page |
| 3D hero | Blender MCP builds a cinema-themed 3D scene and renders hero stills; the page layers Persian typography and GSAP motion on top |

## Defaults applied (not asked)
- Seat locking: 10-minute hold when entering checkout + atomic confirm
  enforced by a database unique constraint (first confirmed booking wins; a
  second buyer gets a clear "seat taken" error).
- Guests can browse movies and showtimes; booking requires an account.
- All internal docs, code, comments and logs are English; user-facing copy is
  Persian RTL. Generated Persian content is verified by tests/scripts, never
  read back into coordinator context.
- Workflow gates: requirements approval, API contract approval, then gated
  deploy approval after QA + security pass.

## Open questions
None blocking. Resolved by defaults above.
