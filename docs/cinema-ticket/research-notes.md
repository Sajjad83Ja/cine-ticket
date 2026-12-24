# Research notes — CineTicket (cinema-ticket), accessed 2026-12-24

Budget used: 1 search (blocked), 4 sources opened (1 npm registry, 3 pages of cinematicket.org),
9 browser tool calls of 12 allowed. Browser-first via Playwright MCP. Research stopped early:
remaining sources were blocked or would not change the requirements.

## Domain summary
- Iranian cinema ticketing sites are Persian/RTL, mobile-first web apps (SPA) where the
  visitor first picks a city, then a movie, then a cinema/showtime, then seats and payment
  (observed structure of cinematicket.org; seat map itself not inspected — see BLOCKED notes).
- Movie discovery cards show: title, director, genre, duration in minutes, rating out of 5,
  vote count, and a "buy ticket" call to action. Source: S2, S3.
- Accounts: header exposes a login/register entry point; browsing works without login. Source: S2.
- Numbers on the site are rendered in Persian digits with Persian thousands separators. Source: S2.

## Comparable products
| Product | URL | What to borrow | What to avoid |
|---|---|---|---|
| CinemaTicket (Iran) | https://cinematicket.org/ | Movie card fields (title, director, genre, duration, rating/votes); header search + city selector + login/register; "buy ticket" CTA per movie; Persian-digit formatting | City-gate modal on every visit; heavy ad/analytics scripts; SPA that shows skeleton loaders with no content in static snapshot |
| IranTiket | https://www.irantiket.com/ | (intended comparable) | BLOCKED: DNS did not resolve from research environment |
| npm `vazirmatn` | https://registry.npmjs.org/vazirmatn/latest | Self-hosted Persian font package (OFL) | n/a |

## Rules and regulations
- No regulatory requirement was verified in this session. CineTicket uses fictional movies,
  showtimes, and a simulated payment step with no real money and no real personal data, so no
  payment-processor or cinema-regulator compliance is claimed or required for the MVP.
  (Inference; real Iranian ticketing rules are UNVERIFIED.)

## Claims and sources
- [S1] npm package `vazirmatn` exists; latest version 33.0.3; license OFL; description
  "Vazirmatn is a Persian/Arabic font"; repository github.com/rastikerdar/vazirmatn.
  Source: https://registry.npmjs.org/vazirmatn/latest (accessed 2026-12-24)
- [S2] cinematicket.org home page is Persian/RTL. Header: search box, city selector button,
  "login or register" button, link to cinema listing. Movie cards show title, director,
  rating out of 5 with vote count, duration in minutes, genre, and a "buy ticket" link to
  `/movie/detail/<id>`. A sales table renders large amounts with Persian thousands separators.
  Footer links: support, FAQ, rules/terms, coming soon, about.
  Source: https://cinematicket.org/ (accessed 2026-12-24)
- [S3] cinematicket.org movie detail page (`/movie/detail/10492`) opens with a city-selection
  dialog ("select your city to see cinema schedules"); the page is an SPA whose seat map did
  not render in the accessibility snapshot. Source: https://cinematicket.org/movie/detail/10492
  (accessed 2026-12-24)
- [S4-NO CONTENT] https://cinematicket.org/terms returned only header/footer in the snapshot;
  no terms text was readable. No claims taken from it. (accessed 2026-12-24)

## BLOCKED routes
- https://www.npmjs.com/package/vazirmatn — HTTP 403, Cloudflare challenge. Not retried.
- https://html.duckduckgo.com/html/?q=Iranian+cinema+ticket+booking+seat+map+cinematicket+iranticket
  — DuckDuckGo bot CAPTCHA. Not retried. (This was search 1 of 3; no further searches attempted.)
- https://www.irantiket.com/ and https://www.iranticket.com/ — ERR_NAME_NOT_RESOLVED (DNS).
- No CDN URL for Vazirmatn was verified (CDN availability UNVERIFIED).

## Inferences (unverified)
- I1. Ticket prices in Iranian cinema sites are normally quoted in Toman and shown with Persian
  digits; CineTicket will store integer Toman amounts and format them with `fa-IR` locale.
  (Formatting claim from S2; Toman convention UNVERIFIED.)
- I2. A usable seat-map UX needs: a screen indicator at the front, numbered rows, seat states
  (available / held / sold / selected), a color legend, a max-seat counter, and a visible
  countdown while seats are held. This is a standard pattern; no source verified it in this session.
- I3. Typical online seat-reservation flows hold selected seats for a short timer (commonly
  ~10 minutes) during checkout, then release them if payment is not completed. Chosen as a
  product decision here (10 min), not sourced.
- I4. Installing Vazirmatn from npm and self-hosting the woff2 files avoids a runtime CDN
  dependency; if only a CDN is reachable, the same package's files are the fallback.
- I5. "Seat taken" conflicts are best surfaced as HTTP 409 with a machine-readable error code
  so the frontend can show a Persian message and refresh the seat map.

## Impact on requirements
- FR: movie cards with title/director/genre/duration/rating; city-agnostic single cinema for MVP;
  Persian-digit formatting; RTL layout; Vazirmatn via npm package `vazirmatn` (version 33.0.3,
  OFL) self-hosted; login/register in header; seat states + legend + 10-min hold countdown;
  409 conflict handling with seat-map refresh.
- NFR: Persian digits for all prices/times/codes; no external CDN dependency required at runtime;
  license notice for Vazirmatn (OFL) included.
- Out of scope for MVP: city selector, cinemas directory, real payment, real movie data.
