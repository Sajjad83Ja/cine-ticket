# Hero art direction — CineTicket homepage

Date: 2026-12-25 · Scope: homepage hero only (backend, API, auth, holds and booking untouched)
Authority: **frontend-design** is the final design authority. `ui-ux-pro-max` ran once, for
colour / typography / style options only; its suggestions were treated as options and either
adopted, adapted or rejected below.

## 1. ui-ux-pro-max pass (one pass, three option queries)

| Query | Top options returned | Decision |
|---|---|---|
| style: cinema / film archive shelf, editorial, warm dark + light, RTL | `vintage-analog-retro-film` (RTL full), `dark-mode-oled` (light not recommended), `editorial-grid-magazine` (RTL caveats), `neumorphism`, `cyberpunk-ui` | **Adapt** the archival materiality of vintage-analog (paper labels, muted warmth) without VHS/grain gimmicks. **Adapt** editorial-grid's whitespace and hierarchy (not its multi-column news grid). **Reject** OLED pure black, neumorphism and cyberpunk. |
| colour: cinema, warm dark + light, editorial | Theater/Cinema (`#1E1B4B` indigo, `#CA8A04` gold on `#0F0F23`), Video Streaming (`#000000` + `#E11D48`), Magazine/Blog (editorial black + pink) | **Reject** the indigo-and-gold theatre palette: it is the generic black-and-gold template the brief bans. Keep only the idea of "dramatic dark + one spotlight"; rebuild it as warm, low-chroma archive materials with a single cinnabar accent. No light-theme row was returned, so the light palette is designed from the same materials (daylight reading room). |
| typography: cinema, editorial, Persian display headline | Playfair Display + Inter, Playfair Display + Source Serif, Inter system, Inter + Playfair, Newsreader + Roboto | **Reject** all pairs as-is: none covers Persian glyphs and loading Latin webfonts would add weight for no benefit. **Adopt** the underlying principle (a high-contrast display face against a calm, legible UI face) with Persian-native, self-hosted faces: **Markazi Text** (OFL, display) + **Vazirmatn** (OFL, UI/body). |

## 2. Direction (frontend-design): "The Archive at Closing Time"

A calm, expensive film archive shelf. Not a streaming-service carousel, not a black-and-gold
cinema template. The hero behaves like a physical shelf of clothbound archive cases: neighbours
stand as quiet spines with paper labels, the active case has been turned to face the visitor
with its real poster, and opening it slides out the film disc and the evening's showtimes.

- **Whitespace, then the poster.** The shelf floats in a wide, quiet field. Nothing competes
  with the active poster: no kicker bar, no statistics, no badges, no rating pills, no buttons
  stacked beside the copy.
- **Before opening** the visitor sees only: the brand (site header), one short headline, the
  shelf, and the active film's title + genre (plus quiet shelf controls and a single interaction
  hint). No duration, rating, synopsis, showtime, price or seat count.
- **After opening** (click / Enter / Space on the active case) the case cover swings open, the
  disc slides out and spins into place, and only then the panel reveals the next showtimes,
  ticket price, remaining seats and the seat-selection CTA (link to `/showtimes/:id`).
- **No emoji, no generated poster art.** Posters are the six existing SVG assets; spines are
  typeset paper labels with a restrained per-film cloth tone drawn from each poster's own palette.

## 3. Colour — disciplined, warm, two designed themes

Surfaces are warm (espresso / archival paper), never neutral `#000` or `#111`. Cinnabar
(`--accent`) is reserved for the active state and the primary CTA. Verdigris (`--verdigris`)
means "seats available" and never decorates. There is no gold gradient anywhere.

| Token | Dark — evening screening | Light — daylight reading room | Use |
|---|---|---|---|
| `--bg` | `#14110E` | `#F2ECE1` | page field |
| `--bg-elev` | `#1B1713` | `#F8F3EA` | header, footer, raised band |
| `--surface` | `#221C17` | `#FCF9F3` | case interior, panel |
| `--surface-2` | `#2B241D` | `#ECE4D6` | insets, controls |
| `--line` | `#3B3228` | `#D6C9B6` | hairlines |
| `--line-strong` | `#56493A` | `#B2A38C` | control borders |
| `--ink` | `#F5EFE4` | `#1E1914` | headline, titles (16.4:1 / 14.8:1) |
| `--ink-soft` | `#D9CFC0` | `#3B332A` | secondary text |
| `--ink-muted` | `#B6AA98` | `#5E5447` | hints, labels (>= 6.3:1) |
| `--ink-faint` | `#8F8271` | `#6F6353` | non-essential only (>= 4.9:1) |
| `--accent` | `#E0603F` | `#A6301D` | active state, primary CTA |
| `--accent-bright` | `#F07A5B` | `#C2422B` | accent text on raised surfaces (>= 5.5:1) |
| `--accent-deep` | `#A53A24` | `#7D2214` | pressed / borders |
| `--accent-ink` | `#1B0C07` | `#FFF8F0` | text on accent |
| `--verdigris` | `#74B8AC` | `#1C6960` | available seats |
| `--verdigris-ink` | `#06201C` | `#F1FBF8` | text on verdigris |
| `--label-paper` | `#E8DCC6` | `#E8DCC6` | spine labels (both themes) |
| `--label-ink` | `#1E1711` | `#1E1711` | spine label type |

Per-film cloth tone (spine ground, subtle, derived from the existing posters):
`neon-harbor` `#1F5A63` · `paper-moons` `#7A6647` · `midnight-tram` `#3A2A52` ·
`salt-and-star` `#8A6A3A` · `echo-of-the-hall` `#5A2A2A` · `the-last-projection` `#7D2214`
(cloth tones are material, not accents; links/CTAs stay cinnabar).

Theme rule: **dark is the default** (warm cinematic evening). A header toggle switches to the
light theme, persists the choice in `localStorage`, updates `<html data-theme>` and the
`theme-color` meta. Other pages inherit the tokens, so light theme must stay legible beyond the
hero (convert remaining hardcoded dark colours in `app.css` to tokens or light overrides).

## 4. Typography

| Role | Face | Treatment |
|---|---|---|
| Display | **Markazi Text** 600/700 (self-hosted woff2, arabic + latin subsets, OFL) | headline (short, one line on desktop), active film title, showtime clock times, price figure. Tight leading, no letter-spacing on Persian. |
| UI / body | **Vazirmatn** variable (already self-hosted) | genre, labels, seats, buttons, hint, theme toggle, all other site UI. |
| Spine labels | Vazirmatn 700, vertical (`writing-mode: vertical-rl`) | Persian title only, on a paper label strip. |

Scale (desktop): headline `clamp(2.25rem, 1.6rem + 2.4vw, 3.5rem)` Markazi 700; active film
title `clamp(2rem, 1.5rem + 2vw, 3rem)` Markazi 700; genre `0.95rem` Vazirmatn 500 muted;
showtime time `1.35rem` Markazi 700; price `1.6rem` Markazi 700. Body never below 14px.

## 5. Layout

Desktop (`>= 1024px`) — wide field, shelf centred, lots of air:

```
┌───────────────────────────────────────────────────────────────────────┐
│ header: brand … nav … [theme]                                         │
│                                                                       │
│                این هفته روی پرده                                      │  ← one short headline
│                                                                       │
│        ┌───┐ ┌───┐  ┌──────────────────┐  ┌───┐ ┌───┐                 │
│        │spine│ │spine│ │  active case     │  │spine│ │spine│            │  ← turns to face viewer,
│        └───┘ └───┘  │  [ real poster ] │  └───┘ └───┘                 │    neighbours show spines
│        ═══════════ shelf line ═══════════                            │
│                                                                       │
│        ‹  ›              نام فیلم                                     │  ← title + genre only
│                         ژانر · برای دیدن سانس‌ها قاب را باز کنید        │
└───────────────────────────────────────────────────────────────────────┘
```

Opened state: the cover swings open from its hinge; the disc (black shell + paper label ring in
the film's cloth tone) slides out beside the case and spins down to rest; the details panel
(showtimes, price, remaining seats, CTA) fades/slides in on the space the disc freed. The
panel is not mounted before opening.

Mobile (`< 768px`) — a separate composition, not a shrunken desktop:

```
┌──────────────────────────┐
│ brand … nav … [theme]    │
│  این هفته روی پرده       │
│   ┌──┐ ┌──────────┐ ┌──┐ │  ← only the adjacent spines peek in;
│   │sp│ │  active  │ │sp│ │    active case is much larger
│   └──┘ │  poster  │ └──┘ │
│        └──────────┘      │
│  نام فیلم                │
│  ژانر                    │
│  (tap the case → bottom sheet slides up with disc + details) │
└──────────────────────────┘
```

## 6. Motion & interaction

- Motion answers actions: turning a case (spatial consistency), opening a case / sliding the
  disc (explanation + state), closing. One quiet entrance (headline + shelf settle) on load.
- Curves/durations from existing tokens (`--ease-out`, `--ease-inout`); turning ≈ 520 ms,
  cover open ≈ 420 ms, disc slide ≈ 560 ms, details stagger ≈ 60 ms steps. Interruptible: a new
  target starts from the current state.
- Navigation: pointer drag (horizontal, threshold, snaps to nearest case), horizontal wheel /
  trackpad gesture over the shelf with accumulation + cooldown (vertical page scroll is never
  trapped), on-screen prev/next arrow buttons, keyboard ArrowLeft/ArrowRight (RTL-aware),
  Enter/Space to open the active case, Escape to close. Side cases are buttons too.
- Reduced motion (`prefers-reduced-motion: reduce`): no 3D turn tween, no disc spin, no
  entrance; state changes are immediate, all content visible and usable.
- The shelf never causes horizontal page overflow at 360 px; touch targets >= 44 px.

## 7. Rules checklist

- Blender hero removed from the hero (component, GLB and three/R3F dependencies gone).
- Before opening: brand + short headline + active film title + genre only.
- After opening: showtimes, price, remaining seats, seat-selection CTA.
- No emoji, no black-and-gold, no badge/pill clutter. Persian RTL + Persian display type.
- Reuse `/api/movies`, `/api/movies/:id` and the existing poster SVGs. No backend/API/auth/hold
  changes.

## 8. As built (2026-12-26) and the user's `code.html` reference

Shipped scope: `apps/web/src/components/Hero.tsx`, `apps/web/src/styles/hero.css`,
`apps/web/src/styles/tokens.css`, `apps/web/src/styles/app.css`, `apps/web/src/lib/theme.tsx`
(new dual theme + header toggle), `apps/web/src/content/fa.ts`, `apps/web/src/components/Layout.tsx`,
`apps/web/src/main.tsx`, `apps/web/index.html`, `apps/web/public/fonts/markazi/` (Markazi Text,
OFL), `THIRD_PARTY.md`. Removed: `Hero3D.tsx`, `hero.glb`, `hero-poster.webp`, `three`,
`@react-three/fiber`, `@react-three/drei`, `@types/three`.

Reference samples the user attached (`قفسه شب و روز.html`, `code.html`) were used as ideas only;
nothing was copied. From `code.html` the rebuild keeps the spirit of its choreography in our own
CSS: cases stand in a 3D shelf with the active case facing the viewer and neighbours as spines,
turns glide (520 ms ease-out), the cover swings on its RTL hinge, the disc slides out and spins,
opened neighbours dim, captions/hints swap without layout jump, and the mobile detail is a
separate bottom sheet with a mini opened case.

Not adopted (deliberately, or not delivered): `code.html`'s continuous rAF arc "wheel"
(3 copies, integral-packed spines, pointer tilt, ink-bleed mask, grain overlay, halftone
watermark, custom cursor) was evaluated in a second motion pass but did not land in code, so the
shipped shelf uses discrete stepped 3D slots instead. The result is calmer and cheaper on CPU;
if the wheel is wanted later it is an isolated follow-up inside `Hero.tsx`/`hero.css`.

Screenshot critique rounds (Playwright, local build served by uvicorn on 127.0.0.1:8000):
- Round 1 (`.playwright-mcp/hero-redesign/shots/round1`, fixes in `round1b`): opened case read as
  an empty dark void; hint stayed "open me" while open; redundant seat summary; 1280×800 clipped
  controls; mobile spines hard-cut; mobile mini-case too small. All fixed.
- Round 2 (`.playwright-mcp/hero-redesign/shots/final`): re-shot desktop 1440 dark closed/open,
  light closed/open, 1280×800, mobile 390 dark closed/open, light, 360, and reduced-motion.
  No overflow at 360/390/1280/1440; closed hero shows no digits; keyboard, drag/wheel, side
  click, Escape, theme toggle + persistence verified.
