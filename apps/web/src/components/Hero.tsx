import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent as ReactKeyboardEvent,
  type MouseEvent as ReactMouseEvent,
  type PointerEvent as ReactPointerEvent,
} from 'react';
import { createPortal } from 'react-dom';
import { Link } from 'react-router-dom';
import { api, messageForError } from '../lib/api';
import { fa } from '../content/fa';
import { faCount, faTimeOf, faTomanValue, faWeekdayDateOf } from '../lib/format';
import type { MovieDetail, MovieSummary, Showtime } from '../lib/types';
import { ErrorPanel } from './ui';

const DETAILS_ID = 'hero-details';
const SHEET_TITLE_ID = 'hero-sheet-title';
const DRAG_THRESHOLD = 36;
const WHEEL_THRESHOLD = 40;
const WHEEL_COOLDOWN = 650;

// Cloth tones are material (spine ground, disc label), drawn from each poster's palette.
const CLOTH: Record<string, string> = {
  'neon-harbor': '#1F5A63',
  'paper-moons': '#7A6647',
  'midnight-tram': '#3A2A52',
  'salt-and-star': '#8A6A3A',
  'echo-of-the-hall': '#5A2A2A',
  'the-last-projection': '#7D2214',
};
const clothOf = (slug: string) => CLOTH[slug] ?? '#3A3026';

function useIsMobile(): boolean {
  const [mobile, setMobile] = useState(() =>
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(max-width: 767px)').matches
      : false,
  );
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return;
    const mq = window.matchMedia('(max-width: 767px)');
    const onChange = () => setMobile(mq.matches);
    mq.addEventListener?.('change', onChange);
    return () => mq.removeEventListener?.('change', onChange);
  }, []);
  return mobile;
}

function Chevron({ dir }: { dir: 'left' | 'right' }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width="20"
      height="20"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      <path d={dir === 'left' ? 'M15 5l-7 7 7 7' : 'M9 5l7 7-7 7'} />
    </svg>
  );
}

function CloseIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      width="18"
      height="18"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      aria-hidden="true"
      focusable="false"
    >
      <path d="M6 6l12 12M18 6L6 18" />
    </svg>
  );
}

/** Cover, inner tray and disc. Shared by the active desktop case and the mobile sheet's mini case. */
function CaseArt({ movie, discAttr }: { movie: MovieSummary; discAttr?: boolean }) {
  return (
    <>
      <span className="hero__tray" aria-hidden="true">
        <span className="hero__tray-title">{movie.title}</span>
      </span>
      <span className="hero__disc" {...(discAttr ? { 'data-hero-disc': '' } : {})} aria-hidden="true">
        <span className="hero__disc-face">
          <span className="hero__disc-ring" />
          <span className="hero__disc-hole" />
        </span>
      </span>
      <span className="hero__cover" aria-hidden="true">
        <span className="hero__cover-front">
          <img
            className="hero__poster"
            src={movie.poster_url}
            alt=""
            width={600}
            height={900}
            draggable={false}
            decoding="async"
          />
        </span>
        <span className="hero__cover-back">
          <span className="hero__sleeve-label">{movie.title}</span>
        </span>
      </span>
    </>
  );
}

const priceTextFor = (s: Showtime) =>
  s.price_min === s.price_max
    ? fa.movie.priceFrom(faTomanValue(s.price_min))
    : fa.movie.priceRange(faTomanValue(s.price_min), faTomanValue(s.price_max));

/** Showtimes, price, remaining seats and the seat-selection CTA. Mounted only while open. */
function HeroDetails({
  movie,
  cache,
  inSheet,
  onClose,
}: {
  movie: MovieSummary;
  cache: { current: Map<number, MovieDetail> };
  inSheet?: boolean;
  onClose: () => void;
}) {
  const [detail, setDetail] = useState<MovieDetail | null>(() => cache.current.get(movie.id) ?? null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [pickedId, setPickedId] = useState<number | null>(null);

  useEffect(() => {
    const cached = cache.current.get(movie.id);
    if (cached) {
      setDetail(cached);
      setError(null);
      return;
    }
    const ctrl = new AbortController();
    setDetail(null);
    setError(null);
    api
      .movie(movie.id, ctrl.signal)
      .then((data) => {
        if (ctrl.signal.aborted) return;
        cache.current.set(movie.id, data);
        setDetail(data);
      })
      .catch((err) => {
        if (ctrl.signal.aborted) return;
        setError(messageForError(err));
      });
    return () => ctrl.abort();
  }, [movie.id, attempt, cache]);

  const upcoming = useMemo(() => {
    if (!detail) return [];
    const now = Date.now();
    return detail.upcoming_showtimes
      .filter((s) => !s.is_past && new Date(s.starts_at).getTime() > now)
      .sort((a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime())
      .slice(0, 4);
  }, [detail]);

  const selected =
    upcoming.find((s) => s.id === pickedId && s.available_seats > 0) ??
    upcoming.find((s) => s.available_seats > 0) ??
    null;

  return (
    <div
      className="hero__details"
      id={DETAILS_ID}
      role="region"
      aria-label={fa.hero.detailsAria(movie.title)}
      data-hero-details=""
    >
      <div className="hero__details-head">
        <h3 className="hero__details-title">{fa.hero.showtimesTitle}</h3>
        {!inSheet && (
          <button
            type="button"
            className="hero__close"
            data-hero-close=""
            aria-label={fa.hero.closeLabel}
            onClick={onClose}
          >
            <CloseIcon />
          </button>
        )}
      </div>

      {error ? (
        <div className="hero__details-state" role="alert">
          <p>{error}</p>
          <button type="button" className="btn btn--ghost" onClick={() => setAttempt((a) => a + 1)}>
            {fa.common.retry}
          </button>
        </div>
      ) : !detail ? (
        <p className="hero__details-state" role="status">
          {fa.common.loading}
        </p>
      ) : upcoming.length === 0 ? (
        <p className="hero__details-state">{fa.movie.noShowtimesTitle}</p>
      ) : (
        <>
          <ul className="hero__showtimes">
            {upcoming.map((s) => {
              const soldOut = s.available_seats <= 0;
              const isSel = selected?.id === s.id;
              const seatsText = soldOut
                ? fa.movie.soldOut
                : fa.movie.seatsAvailable(faCount(s.available_seats));
              return (
                <li key={s.id}>
                  <button
                    type="button"
                    className="hero__showtime"
                    aria-pressed={isSel}
                    disabled={soldOut}
                    onClick={() => setPickedId(s.id)}
                  >
                    <span className="hero__showtime-time">{faTimeOf(s.starts_at)}</span>
                    <span className="hero__showtime-meta">
                      <span className="hero__showtime-day">{faWeekdayDateOf(s.starts_at)}</span>
                      <span className="hero__showtime-hall">{s.hall}</span>
                    </span>
                    <span className={`hero__showtime-seats${soldOut ? ' is-soldout' : ''}`}>{seatsText}</span>
                  </button>
                </li>
              );
            })}
          </ul>

          <div className="hero__summary">
            {selected ? (
              <>
                <div className="hero__summary-facts">
                  <p className="hero__fact">
                    <span className="hero__fact-label">{fa.hero.priceLabel}</span>
                    <span className="hero__fact-value">{priceTextFor(selected)}</span>
                  </p>
                  <p className="hero__fact">
                    <span className="hero__fact-label">{fa.hero.seatsLabel}</span>
                    <span className="hero__fact-seats">
                      {fa.common.seatsCount(faCount(selected.available_seats))}
                    </span>
                  </p>
                </div>
                <Link
                  className={`btn btn--primary btn--lg hero__cta${inSheet ? ' btn--block' : ''}`}
                  to={`/showtimes/${selected.id}`}
                >
                  {fa.movie.chooseSeats}
                </Link>
              </>
            ) : (
              <p className="hero__fact">
                <span className="hero__fact-label">{fa.hero.priceLabel}</span>
                <span className="hero__fact-value hero__fact-value--soldout">{fa.movie.soldOut}</span>
              </p>
            )}
          </div>
        </>
      )}
    </div>
  );
}

type Slot = { movie: MovieSummary; index: number; slot: number; visible: boolean };

export function Hero({
  movies,
  loading,
  error,
  onRetry,
}: {
  movies: MovieSummary[] | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}) {
  const mobile = useIsMobile();
  const [rawIndex, setRawIndex] = useState(0);
  const [open, setOpen] = useState(false);

  const count = movies?.length ?? 0;
  const activeIndex = count ? ((rawIndex % count) + count) % count : 0;
  const active = movies && count ? movies[activeIndex] : null;

  const activeIndexRef = useRef(activeIndex);
  activeIndexRef.current = activeIndex;
  const moviesRef = useRef(movies);
  moviesRef.current = movies;
  const pendingFocusRef = useRef<number | null>(null);
  const caseRefs = useRef(new Map<number, HTMLButtonElement>());
  const shelfRef = useRef<HTMLDivElement | null>(null);
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const detailCache = useRef(new Map<number, MovieDetail>());

  const stageOpen = open && !mobile;

  // Roving focus: after a turn or a close, move focus to the current case.
  useEffect(() => {
    const id = pendingFocusRef.current;
    if (id == null) return;
    pendingFocusRef.current = null;
    caseRefs.current.get(id)?.focus({ preventScroll: true });
  }, [activeIndex, open, mobile]);

  // Changing film or breakpoint closes the opened case first.
  useEffect(() => {
    setOpen(false);
  }, [active?.id, mobile]);

  const slots = useMemo<Slot[]>(() => {
    if (!movies || !movies.length) return [];
    const n = movies.length;
    const maxSide = mobile ? 1 : 2;
    return movies.map((movie, index) => {
      let off = (index - activeIndex + n) % n;
      if (off > n / 2) off -= n;
      const visible = Math.abs(off) <= maxSide;
      return { movie, index, slot: visible ? off : off >= 0 ? 3 : -3, visible };
    });
  }, [movies, activeIndex, mobile]);

  const turn = useCallback((dir: 1 | -1, focusNew = false) => {
    const list = moviesRef.current;
    if (!list || list.length < 2) return;
    const nextIdx = (activeIndexRef.current + dir + list.length) % list.length;
    if (focusNew) pendingFocusRef.current = list[nextIdx].id;
    setRawIndex(nextIdx);
    setOpen(false);
  }, []);

  const closeDetails = useCallback(() => {
    const list = moviesRef.current;
    const cur = list && list.length ? list[activeIndexRef.current % list.length] : null;
    if (cur) pendingFocusRef.current = cur.id;
    setOpen(false);
  }, []);

  const selectCase = (index: number) => {
    const list = moviesRef.current;
    if (!list || !list[index]) return;
    pendingFocusRef.current = list[index].id;
    setRawIndex(index);
    setOpen(false);
  };

  // Wheel over the shelf only: accumulate, turn past a threshold with a cooldown.
  // State lives in a ref so the listener is not re-bound (and the cooldown not reset) on every turn.
  const wheelRef = useRef({ acc: 0, lastEvent: 0, lastTurn: 0 });
  useEffect(() => {
    const el = shelfRef.current;
    if (!el || !movies || !movies.length) return;
    const onWheel = (e: WheelEvent) => {
      const useX = Math.abs(e.deltaX) > Math.abs(e.deltaY);
      // Forward is scroll-down, or scroll-left for horizontal gestures (RTL: next sits left, like drag-left).
      const d = useX ? -e.deltaX : e.deltaY;
      if (Math.abs(d) < 1) return;
      const now = performance.now();
      const w = wheelRef.current;
      if (now - w.lastEvent > 260) w.acc = 0;
      w.lastEvent = now;
      w.acc += d;
      if (Math.abs(w.acc) >= WHEEL_THRESHOLD && now - w.lastTurn >= WHEEL_COOLDOWN) {
        e.preventDefault();
        w.lastTurn = now;
        const dir: 1 | -1 = w.acc > 0 ? 1 : -1;
        w.acc = 0;
        turn(dir);
      }
    };
    el.addEventListener('wheel', onWheel, { passive: false });
    return () => el.removeEventListener('wheel', onWheel);
  }, [movies, turn]);

  // Escape closes from anywhere and returns focus to the active case.
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        closeDetails();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, closeDetails]);

  // Mobile sheet: lock page scroll and move focus to the close button; restore on close/unmount.
  useEffect(() => {
    if (!(open && mobile)) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const raf = requestAnimationFrame(() => closeBtnRef.current?.focus());
    return () => {
      cancelAnimationFrame(raf);
      document.body.style.overflow = prevOverflow;
    };
  }, [open, mobile]);

  const dragRef = useRef<{ id: number; x: number; y: number; moved: boolean; captured: boolean } | null>(
    null,
  );
  const suppressClickRef = useRef(false);

  const onPointerDown = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    suppressClickRef.current = false;
    dragRef.current = { id: e.pointerId, x: e.clientX, y: e.clientY, moved: false, captured: false };
  };

  const onPointerMove = (e: ReactPointerEvent<HTMLDivElement>) => {
    const d = dragRef.current;
    if (!d || d.id !== e.pointerId) return;
    const dx = e.clientX - d.x;
    const dy = e.clientY - d.y;
    if (!d.moved && (Math.abs(dx) > 8 || Math.abs(dy) > 8)) {
      d.moved = true;
      // Capture only after movement so plain clicks still reach the case buttons.
      try {
        e.currentTarget.setPointerCapture(e.pointerId);
        d.captured = true;
      } catch {
        /* pointer capture is best-effort */
      }
    }
    if (d.moved) suppressClickRef.current = true;
  };

  const endDrag = (e: ReactPointerEvent<HTMLDivElement>, cancelled: boolean) => {
    const d = dragRef.current;
    if (!d || d.id !== e.pointerId) return;
    dragRef.current = null;
    if (d.captured) {
      try {
        e.currentTarget.releasePointerCapture(e.pointerId);
      } catch {
        /* already released */
      }
    }
    const dx = e.clientX - d.x;
    const dy = e.clientY - d.y;
    if (d.moved) suppressClickRef.current = true;
    if (cancelled) return;
    if (Math.abs(dx) > DRAG_THRESHOLD && Math.abs(dx) > Math.abs(dy)) {
      turn(dx < 0 ? 1 : -1); // drag left -> next (RTL: next case sits to the left)
    }
  };

  const onShelfClickCapture = (e: ReactMouseEvent<HTMLDivElement>) => {
    if (suppressClickRef.current) {
      suppressClickRef.current = false;
      e.preventDefault();
      e.stopPropagation();
    }
  };

  const onShelfKeyDown = (e: ReactKeyboardEvent<HTMLDivElement>) => {
    if (!movies || !movies.length) return;
    if (e.key === 'ArrowLeft') {
      e.preventDefault();
      turn(1, true);
    } else if (e.key === 'ArrowRight') {
      e.preventDefault();
      turn(-1, true);
    } else if (e.key === 'Home') {
      e.preventDefault();
      pendingFocusRef.current = movies[0].id;
      setRawIndex(0);
      setOpen(false);
    } else if (e.key === 'End') {
      e.preventDefault();
      pendingFocusRef.current = movies[movies.length - 1].id;
      setRawIndex(movies.length - 1);
      setOpen(false);
    }
  };

  const toggleOpen = () => {
    if (!active) return;
    if (open) pendingFocusRef.current = active.id;
    setOpen(!open);
  };

  const trapSheetFocus = (e: ReactKeyboardEvent<HTMLDivElement>) => {
    if (e.key !== 'Tab') return;
    const root = e.currentTarget;
    const items = Array.from(
      root.querySelectorAll<HTMLElement>('a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])'),
    ).filter((el) => el.offsetParent !== null);
    if (!items.length) return;
    const first = items[0];
    const last = items[items.length - 1];
    const current = document.activeElement;
    if (e.shiftKey && (current === first || !root.contains(current))) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && current === last) {
      e.preventDefault();
      first.focus();
    }
  };

  const hasMovies = !!movies && movies.length > 0;

  return (
    <section className={`hero${stageOpen ? ' hero--open' : ''}`} aria-labelledby="hero-heading">
      <h1 className="hero__headline" id="hero-heading">
        {fa.hero.headline}
      </h1>

      {error && !movies ? (
        <div className="hero__error">
          <ErrorPanel title={fa.hero.error} message={error} onRetry={onRetry} />
        </div>
      ) : (loading && !movies) || (!movies && !error) ? (
        <div className="hero__placeholder" role="status">
          <span className="hero__placeholder-shelf" aria-hidden="true" />
          <span className="hero__placeholder-text">{fa.hero.loading}</span>
        </div>
      ) : !hasMovies || !active ? (
        <p className="hero__empty">{fa.hero.empty}</p>
      ) : (
        <div className="hero__show">
          <div className="hero__shelf-wrap">
            <div className="hero__stage">
              <div
                className="hero__shelf"
                ref={shelfRef}
                role="group"
                aria-label={fa.hero.shelfAria}
                data-hero-shelf=""
                onKeyDown={onShelfKeyDown}
                onPointerDown={onPointerDown}
                onPointerMove={onPointerMove}
                onPointerUp={(e) => endDrag(e, false)}
                onPointerCancel={(e) => endDrag(e, true)}
                onClickCapture={onShelfClickCapture}
              >
                {slots.map(({ movie: m, index, slot, visible }) => {
                  const style = { '--cloth': clothOf(m.slug) } as CSSProperties;
                  const setCaseRef = (el: HTMLButtonElement | null) => {
                    if (el) caseRefs.current.set(m.id, el);
                    else caseRefs.current.delete(m.id);
                  };
                  if (slot === 0) {
                    const isOpen = stageOpen;
                    return (
                      <button
                        key={m.id}
                        ref={setCaseRef}
                        type="button"
                        className={`hero__case hero__case--active hero__art${isOpen ? ' is-open' : ''}`}
                        style={style}
                        data-hero-active=""
                        data-offset="0"
                        aria-label={fa.hero.caseAria(m.title, m.genre)}
                        aria-expanded={open}
                        aria-controls={open ? DETAILS_ID : undefined}
                        aria-current="true"
                        onClick={toggleOpen}
                      >
                        <CaseArt movie={m} discAttr={!open || !mobile} />
                      </button>
                    );
                  }
                  return (
                    <button
                      key={m.id}
                      ref={setCaseRef}
                      type="button"
                      className={`hero__case hero__case--side${visible ? '' : ' hero__case--hidden'}`}
                      style={style}
                      data-hero-side={visible ? '' : undefined}
                      data-offset={String(slot)}
                      tabIndex={-1}
                      aria-hidden={visible ? undefined : true}
                      aria-label={visible ? fa.hero.caseAria(m.title, m.genre) : undefined}
                      onClick={() => selectCase(index)}
                    >
                      <span className="hero__spine" aria-hidden="true">
                        <span className="hero__spine-label">{m.title}</span>
                      </span>
                    </button>
                  );
                })}
                <span className="hero__ledge" aria-hidden="true" />
              </div>
            </div>

            <div className="hero__caption">
              <h2 className="hero__title" data-hero-title="">
                {active.title}
              </h2>
              <p className="hero__genre">{active.genre}</p>
            </div>

            <div className="hero__controls">
              <button
                type="button"
                className="hero__arrow"
                aria-label={fa.hero.prev}
                onClick={() => turn(-1, true)}
              >
                <Chevron dir="right" />
              </button>
              <button
                type="button"
                className="hero__arrow"
                aria-label={fa.hero.next}
                onClick={() => turn(1, true)}
              >
                <Chevron dir="left" />
              </button>
              <p className="hero__hint" data-hero-hint="">
                {open ? fa.hero.hintOpen : fa.hero.hint}
              </p>
            </div>
          </div>

          {open && !mobile && (
            <HeroDetails key={active.id} movie={active} cache={detailCache} onClose={closeDetails} />
          )}
        </div>
      )}

      <p className="hero__live sr-only" aria-live="polite" aria-atomic="true">
        {active ? active.title : ''}
      </p>

      {open &&
        mobile &&
        active &&
        createPortal(
          <>
            <div className="hero-sheet__backdrop" aria-hidden="true" onClick={closeDetails} />
            <div
              className="hero-sheet"
              role="dialog"
              aria-modal="true"
              aria-labelledby={SHEET_TITLE_ID}
              onKeyDown={trapSheetFocus}
            >
              <div className="hero-sheet__panel">
                <span className="hero-sheet__handle" aria-hidden="true" />
                <button
                  ref={closeBtnRef}
                  type="button"
                  className="hero-sheet__close"
                  data-hero-close=""
                  aria-label={fa.hero.closeLabel}
                  onClick={closeDetails}
                >
                  <CloseIcon />
                </button>
                <div className="hero-sheet__row">
                  <div className="hero-sheet__art" role="img" aria-label={fa.hero.discLabel(active.title)}>
                    <div className="hero__art is-open" style={{ '--cloth': clothOf(active.slug) } as CSSProperties}>
                      <CaseArt movie={active} discAttr />
                    </div>
                  </div>
                  <div className="hero-sheet__heading">
                    <h2 className="hero-sheet__title" id={SHEET_TITLE_ID}>
                      {active.title}
                    </h2>
                    <p className="hero-sheet__genre">{active.genre}</p>
                  </div>
                </div>
                <HeroDetails key={active.id} movie={active} cache={detailCache} inSheet onClose={closeDetails} />
              </div>
            </div>
          </>,
          document.body,
        )}
    </section>
  );
}
