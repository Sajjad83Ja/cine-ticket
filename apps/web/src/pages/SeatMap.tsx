import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api, ApiError, messageForError } from '../lib/api';
import { useAuth } from '../lib/auth';
import { fa } from '../content/fa';
import {
  faCount,
  faSeatIdShort,
  faSeatShort,
  faTimeOf,
  faToman,
  faTomanValue,
  faWeekdayDateOf,
} from '../lib/format';
import type { SeatMap as SeatMapType, SeatStateItem, SeatTier } from '../lib/types';
import { ErrorPanel, Loading } from '../components/ui';

const MAX_SEATS = 6;
const POLL_MS = 5000;

type SeatVisual = 'available' | 'selected' | 'held' | 'sold' | 'mine';

const seatVisual = (s: SeatStateItem, selected: boolean): SeatVisual => {
  if (selected) return 'selected';
  if (s.state === 'sold') return 'sold';
  if (s.state === 'held') return s.held_by_me ? 'mine' : 'held';
  return 'available';
};

const stateCopy = (v: SeatVisual): string => {
  switch (v) {
    case 'selected':
      return fa.seatMap.stateSelected;
    case 'held':
      return fa.seatMap.stateHeld;
    case 'mine':
      return fa.seatMap.stateHeldByMe;
    case 'sold':
      return fa.seatMap.stateSold;
    default:
      return fa.seatMap.stateAvailable;
  }
};

const tierCopy = (t: SeatTier): string => (t === 'vip' ? fa.seatMap.tierVip : fa.seatMap.tierStandard);

// Non-color cues rendered inside each seat (AC-12): shape/pattern per state.
function SeatGlyph({ visual }: { visual: SeatVisual }) {
  if (visual === 'selected') {
    return (
      <svg className="seat__glyph" viewBox="0 0 16 16" aria-hidden="true">
        <path d="M3 8.5 6.5 12 13 4.5" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    );
  }
  if (visual === 'sold') {
    return (
      <svg className="seat__glyph" viewBox="0 0 16 16" aria-hidden="true">
        <path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
      </svg>
    );
  }
  if (visual === 'held' || visual === 'mine') {
    return (
      <svg className="seat__glyph" viewBox="0 0 16 16" aria-hidden="true">
        <rect x="3.5" y="7" width="9" height="6.5" rx="1.6" fill="none" stroke="currentColor" strokeWidth="1.8" />
        <path d="M5.5 7V5.2a2.5 2.5 0 0 1 5 0V7" fill="none" stroke="currentColor" strokeWidth="1.8" />
      </svg>
    );
  }
  return null;
}

export function SeatMapPage() {
  const { id = '' } = useParams();
  const navigate = useNavigate();
  const { user, booting } = useAuth();

  const [map, setMap] = useState<SeatMapType | null>(null);
  const [status, setStatus] = useState<'loading' | 'ready' | 'notfound' | 'error'>('loading');
  const [errorMsg, setErrorMsg] = useState('');
  const [selected, setSelected] = useState<string[]>([]);
  const [focusId, setFocusId] = useState<string | null>(null);
  const [limitMsg, setLimitMsg] = useState<string | null>(null);
  const [banner, setBanner] = useState<{ kind: 'error' | 'info'; text: string } | null>(null);
  const [creating, setCreating] = useState(false);
  const [liveMsg, setLiveMsg] = useState('');
  const [skewMs, setSkewMs] = useState(0);
  const [nowMs, setNowMs] = useState(() => Date.now());
  const [attempt, setAttempt] = useState(0);

  const seatRefs = useRef(new Map<string, HTMLButtonElement>());
  const pendingFocus = useRef<string | null>(null);
  const selectedRef = useRef(selected);
  selectedRef.current = selected;

  const mapRef = useRef<SeatMapType | null>(null);
  mapRef.current = map;

  const applyMap = useCallback((incoming: SeatMapType, announceChanges = false) => {
    const prev = mapRef.current;
    setMap(incoming);
    setSkewMs(new Date(incoming.server_time).getTime() - Date.now());
    // Keep only still-selectable seats; drop any that became held/sold.
    const byId = new Map(incoming.seats.map((s) => [s.seat_id, s]));
    const current = selectedRef.current;
    const kept = current.filter((sid) => {
      const s = byId.get(sid);
      return s && s.state === 'available' && !s.held_by_me;
    });
    if (kept.length !== current.length) {
      setSelected(kept);
      // Never overwrite a more specific error banner (e.g. SEAT_TAKEN) with this hint.
      setBanner((b) => (b && b.kind === 'error' ? b : { kind: 'info', text: fa.seatMap.selectionRemoved }));
    }
    if (announceChanges && prev) {
      const changed = incoming.seats.some((s) => {
        const old = prev.seats.find((p) => p.seat_id === s.seat_id);
        return old && (old.state !== s.state || old.held_by_me !== s.held_by_me);
      });
      if (changed) setLiveMsg(fa.seatMap.liveUpdated);
    }
  }, []);

  // Initial load.
  useEffect(() => {
    if (!/^\d+$/.test(id)) {
      setStatus('notfound');
      return;
    }
    const ctrl = new AbortController();
    setStatus('loading');
    setSelected([]);
    setBanner(null);
    api
      .seatMap(id, ctrl.signal)
      .then((res) => {
        applyMap(res);
        setStatus('ready');
        setFocusId((f) => f ?? firstSelectableId(res));
      })
      .catch((err) => {
        if (ctrl.signal.aborted) return;
        if (err instanceof ApiError && err.code === 'NOT_FOUND') setStatus('notfound');
        else {
          setErrorMsg(messageForError(err));
          setStatus('error');
        }
      });
    return () => ctrl.abort();
  }, [id, attempt, applyMap]);

  useEffect(() => {
    document.title = map ? `${fa.seatMap.mapAria(map.showtime.movie_title)} — ${fa.brand}` : fa.documentTitle;
    return () => {
      document.title = fa.documentTitle;
    };
  }, [map]);

  // Poll every 5 s + on window focus (AC-14). Paused while the tab is hidden.
  useEffect(() => {
    if (status !== 'ready' || !/^\d+$/.test(id)) return;
    let ctrl: AbortController | null = null;
    const refresh = () => {
      if (document.visibilityState === 'hidden') return;
      ctrl?.abort();
      ctrl = new AbortController();
      api
        .seatMap(id, ctrl.signal)
        .then((res) => applyMap(res, true))
        .catch(() => {
          /* transient poll failure: keep last map */
        });
    };
    const timer = window.setInterval(refresh, POLL_MS);
    const onFocus = () => refresh();
    const onVis = () => {
      if (document.visibilityState === 'visible') refresh();
    };
    window.addEventListener('focus', onFocus);
    document.addEventListener('visibilitychange', onVis);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener('focus', onFocus);
      document.removeEventListener('visibilitychange', onVis);
      ctrl?.abort();
    };
  }, [id, status, applyMap]);

  // Clock for "showtime past" checks (uses server-corrected time).
  useEffect(() => {
    if (status !== 'ready') return;
    const t = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, [status]);

  // Roving tabindex focus handoff.
  useEffect(() => {
    const target = pendingFocus.current;
    if (!target) return;
    const el = seatRefs.current.get(target);
    if (el) {
      el.focus();
      pendingFocus.current = null;
    }
  }, [focusId, map]);

  const rows = useMemo(() => {
    if (!map) return [];
    const byRow = new Map<number, SeatStateItem[]>();
    for (const s of map.seats) {
      const list = byRow.get(s.row);
      if (list) list.push(s);
      else byRow.set(s.row, [s]);
    }
    return [...byRow.entries()]
      .sort((a, b) => a[0] - b[0])
      .map(([row, seats]) => ({ row, seats: seats.sort((a, b) => a.seat - b.seat) }));
  }, [map]);

  const selectedSeats = useMemo(
    () => (map ? selected.map((sid) => map.seats.find((s) => s.seat_id === sid)).filter((s): s is SeatStateItem => !!s) : []),
    [map, selected],
  );
  const total = selectedSeats.reduce((sum, s) => sum + s.price, 0);

  const myHoldId = useMemo(() => {
    if (!map) return null;
    const mine = map.seats.find((s) => s.held_by_me && s.hold_id);
    return mine?.hold_id ?? null;
  }, [map]);

  const showtimePast = map ? map.showtime.is_past || new Date(map.showtime.starts_at).getTime() <= nowMs + skewMs : false;

  const announceSelection = (nextIds: string[]) => {
    const seats = map ? nextIds.map((sid) => map.seats.find((s) => s.seat_id === sid)).filter((s): s is SeatStateItem => !!s) : [];
    const sum = seats.reduce((a, s) => a + s.price, 0);
    const labels = seats.map((s) => faSeatShort(s.row, s.seat)).join(fa.common.seatSeparator);
    setLiveMsg(seats.length ? fa.seatMap.selectedAnnounce(labels, faTomanValue(sum)) : fa.seatMap.deselectedAnnounce('', faTomanValue(0)));
  };

  const toggleSeat = (s: SeatStateItem) => {
    if (showtimePast) return;
    if (s.state !== 'available' || s.held_by_me) {
      setLiveMsg(fa.seatMap.seatUnavailable(stateCopy(seatVisual(s, false))));
      return;
    }
    setLimitMsg(null);
    const isSel = selected.includes(s.seat_id);
    if (isSel) {
      const next = selected.filter((x) => x !== s.seat_id);
      setSelected(next);
      announceSelection(next);
      return;
    }
    if (selected.length >= MAX_SEATS) {
      setLimitMsg(fa.seatMap.limitReached);
      setLiveMsg(fa.seatMap.limitReached);
      return;
    }
    const next = [...selected, s.seat_id];
    setSelected(next);
    announceSelection(next);
  };

  const onSeatKeyDown = (e: KeyboardEvent<HTMLButtonElement>, seat: SeatStateItem) => {
    const { row, seat: col } = seat;
    let nextRow = row;
    let nextCol = col;
    switch (e.key) {
      case 'ArrowUp':
        nextRow = Math.max(1, row - 1);
        break;
      case 'ArrowDown':
        nextRow = Math.min(8, row + 1);
        break;
      case 'ArrowLeft':
        // RTL: left arrow moves toward the next higher seat number (visually to the left).
        nextCol = Math.min(10, col + 1);
        break;
      case 'ArrowRight':
        nextCol = Math.max(1, col - 1);
        break;
      case 'Home':
        nextCol = 1;
        break;
      case 'End':
        nextCol = 10;
        break;
      case 'Enter':
      case ' ':
        e.preventDefault();
        toggleSeat(seat);
        return;
      default:
        return;
    }
    e.preventDefault();
    const targetId = `R${nextRow}-S${nextCol}`;
    if (targetId === seat.seat_id) return;
    pendingFocus.current = targetId;
    setFocusId(targetId);
  };

  const onContinue = async () => {
    if (!map) return;
    if (selectedSeats.length === 0) return;
    if (!user) {
      // Guest: no hold is created; return to this showtime after login (AC-20).
      navigate(`/login?next=${encodeURIComponent(`/showtimes/${id}`)}`, {
        state: { notice: fa.seatMap.guestNotice },
      });
      return;
    }
    setCreating(true);
    setBanner(null);
    setLimitMsg(null);
    try {
      const hold = await api.createHold({ showtime_id: map.showtime.id, seat_ids: selected });
      setLiveMsg(fa.seatMap.holdCreated);
      navigate(`/checkout/${hold.id}`);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.code === 'SEAT_TAKEN') {
          const conflict = (err.details.conflicting_seats ?? []).map(faSeatIdShort).join(fa.common.seatSeparator);
          setBanner({ kind: 'error', text: conflict ? fa.seatMap.seatTakenBody(conflict) : fa.errors.SEAT_TAKEN });
          setLiveMsg(fa.errors.SEAT_TAKEN);
          // Refresh the map so the conflict is visible; selection is pruned by applyMap.
          try {
            const fresh = await api.seatMap(id);
            applyMap(fresh);
          } catch {
            /* keep the message; the next poll will refresh */
          }
        } else if (err.code === 'UNAUTHENTICATED') {
          navigate(`/login?next=${encodeURIComponent(`/showtimes/${id}`)}`, { state: { notice: fa.seatMap.guestNotice } });
        } else if (err.code === 'HOLD_LIMIT_EXCEEDED') {
          setLimitMsg(fa.errors.HOLD_LIMIT_EXCEEDED);
          setLiveMsg(fa.errors.HOLD_LIMIT_EXCEEDED);
        } else if (err.code === 'SHOWTIME_PAST') {
          setBanner({ kind: 'error', text: fa.errors.SHOWTIME_PAST });
          setLiveMsg(fa.errors.SHOWTIME_PAST);
        } else {
          setBanner({ kind: 'error', text: err.userMessage });
          setLiveMsg(err.userMessage);
        }
      } else {
        setBanner({ kind: 'error', text: fa.common.genericError });
      }
    } finally {
      setCreating(false);
    }
  };

  if (status === 'loading') {
    return (
      <div className="page-shell">
        <Loading />
      </div>
    );
  }
  if (status === 'notfound' || !map) {
    if (status === 'error') {
      return (
        <div className="page-shell">
          <ErrorPanel message={errorMsg || fa.seatMap.loadError} onRetry={() => setAttempt((n) => n + 1)} />
        </div>
      );
    }
    return (
      <div className="page-shell">
        <div className="state state--notfound">
          <span className="state__mark" aria-hidden="true">{fa.states.markQuestion}</span>
          <h1 className="state__title">{fa.seatMap.notFoundTitle}</h1>
          <p className="state__body">{fa.seatMap.notFoundBody}</p>
          <Link className="btn btn--primary" to="/">{fa.seatMap.notFoundCta}</Link>
        </div>
      </div>
    );
  }

  const { showtime } = map;
  const isFull = showtime.available_seats <= 0;
  const focusableId = focusId && map.seats.some((s) => s.seat_id === focusId) ? focusId : firstSelectableId(map);
  const standardPrice = map.seats.find((s) => s.tier === 'standard')?.price ?? showtime.price_min;
  const vipPrice = map.seats.find((s) => s.tier === 'vip')?.price ?? showtime.price_max;

  return (
    <div className="page-shell seat-page">
      <header className="seat-head">
        <Link to={`/movies/${showtime.movie_id}`} className="back-link">
          <span aria-hidden="true">→</span>
          {fa.seatMap.backToMovie}
        </Link>
        <div className="seat-head__row">
          <img
            className="seat-head__poster"
            src={showtime.movie_poster_url}
            alt={fa.home.posterAlt(showtime.movie_title)}
            width={72}
            height={108}
            decoding="async"
          />
          <div className="seat-head__info">
            <h1 className="seat-head__title">{showtime.movie_title}</h1>
            <p className="seat-head__meta">
              <span>{faWeekdayDateOf(showtime.starts_at)}</span>
              <span className="dot" aria-hidden="true" />
              <span>{faTimeOf(showtime.starts_at)}</span>
              <span className="dot" aria-hidden="true" />
              <span>{showtime.hall}</span>
            </p>
            <p className="seat-head__prices">
              {fa.seatMap.standardNote(faTomanValue(standardPrice))}
              <span className="dot" aria-hidden="true" />
              {fa.seatMap.vipNote(faTomanValue(vipPrice))}
            </p>
          </div>
        </div>
      </header>

      <div className="seat-live" aria-live="polite" role="status">
        {liveMsg}
      </div>

      {banner && (
        <div className={`callout callout--${banner.kind}`} role={banner.kind === 'error' ? 'alert' : 'status'}>
          <p>{banner.text}</p>
          <button type="button" className="callout__close" aria-label={fa.seatMap.closeBanner} onClick={() => setBanner(null)}>
            ×
          </button>
        </div>
      )}

      {showtimePast ? (
        <div className="state state--notfound">
          <span className="state__mark" aria-hidden="true">{fa.states.markExpired}</span>
          <h2 className="state__title">{fa.seatMap.pastTitle}</h2>
          <p className="state__body">{fa.seatMap.pastBody}</p>
          <Link className="btn btn--primary" to={`/movies/${showtime.movie_id}`}>{fa.seatMap.backToMovie}</Link>
        </div>
      ) : isFull && !myHoldId ? (
        <div className="state state--notfound">
          <span className="state__mark" aria-hidden="true">{fa.states.markFull}</span>
          <h2 className="state__title">{fa.seatMap.soldOutTitle}</h2>
          <p className="state__body">{fa.seatMap.soldOutBody}</p>
          <Link className="btn btn--primary" to={`/movies/${showtime.movie_id}`}>{fa.seatMap.backToMovie}</Link>
        </div>
      ) : (
        <div className="seat-layout">
          <section className="seat-stage" aria-label={fa.seatMap.mapAria(showtime.movie_title)}>
            <div className="screen-indicator" aria-hidden="true">
              <span className="screen-indicator__glow" />
              <span className="screen-indicator__label">{fa.seatMap.screen}</span>
            </div>
            <p className="screen-hint">{fa.seatMap.screenHint}</p>

            <div className="seat-grid-wrap">
              <div className="seat-grid" aria-label={fa.seatMap.mapAria(showtime.movie_title)}>
                {rows.map(({ row, seats }) => (
                  <div className="seat-row" key={row}>
                    <span className="seat-row__label" aria-hidden="true">
                      {fa.seatMap.rowLabel(faCount(row))}
                      {row >= 7 && <span className="seat-row__vip">{fa.seatMap.vip}</span>}
                    </span>
                    <div className="seat-row__seats">
                      {seats.map((s) => {
                        const isSel = selected.includes(s.seat_id);
                        const visual = seatVisual(s, isSel);
                        const selectable = s.state === 'available' && !s.held_by_me && !showtimePast;
                        const name = fa.seatMap.seatAria(
                          faCount(s.row),
                          faCount(s.seat),
                          tierCopy(s.tier),
                          faTomanValue(s.price),
                          stateCopy(visual),
                        );
                        return (
                          <button
                            key={s.seat_id}
                            ref={(el) => {
                              if (el) seatRefs.current.set(s.seat_id, el);
                              else seatRefs.current.delete(s.seat_id);
                            }}
                            type="button"
                            className={`seat seat--${visual} seat--tier-${s.tier}`}
                            data-state={visual}
                            aria-label={name}
                            aria-pressed={selectable || isSel ? isSel : undefined}
                            aria-disabled={!selectable && !isSel ? true : undefined}
                            tabIndex={s.seat_id === focusableId ? 0 : -1}
                            onClick={() => {
                              setFocusId(s.seat_id);
                              toggleSeat(s);
                            }}
                            onFocus={() => setFocusId(s.seat_id)}
                            onKeyDown={(e) => onSeatKeyDown(e, s)}
                          >
                            <span className="seat__num" aria-hidden="true">{faCount(s.seat)}</span>
                            <SeatGlyph visual={visual} />
                          </button>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <ul className="seat-legend" aria-label={fa.seatMap.legendTitle}>
              <li className="legend-item">
                <span className="legend-swatch seat--available" aria-hidden="true">{null}</span>
                <span>{fa.seatMap.stateAvailable}</span>
              </li>
              <li className="legend-item">
                <span className="legend-swatch seat--selected" aria-hidden="true">
                  <SeatGlyph visual="selected" />
                </span>
                <span>{fa.seatMap.stateSelected}</span>
              </li>
              <li className="legend-item">
                <span className="legend-swatch seat--held" aria-hidden="true">
                  <SeatGlyph visual="held" />
                </span>
                <span>{fa.seatMap.stateHeld}</span>
              </li>
              <li className="legend-item">
                <span className="legend-swatch seat--mine" aria-hidden="true">
                  <SeatGlyph visual="mine" />
                </span>
                <span>{fa.seatMap.stateHeldByMe}</span>
              </li>
              <li className="legend-item">
                <span className="legend-swatch seat--sold" aria-hidden="true">
                  <SeatGlyph visual="sold" />
                </span>
                <span>{fa.seatMap.stateSold}</span>
              </li>
              <li className="legend-item legend-item--vip">
                <span className="legend-vip" aria-hidden="true">{fa.seatMap.vip}</span>
                <span>{fa.seatMap.vipNote(faTomanValue(vipPrice))}</span>
              </li>
            </ul>
            <p className="seat-help">{fa.seatMap.helpText}</p>
          </section>

          <aside className="seat-panel" aria-labelledby="summary-heading">
            {myHoldId && (
              <div className="callout callout--info resume-card">
                <h2 className="resume-card__title">{fa.seatMap.resumeTitle}</h2>
                <p>{fa.seatMap.resumeBody}</p>
                <Link className="btn btn--primary btn--block" to={`/checkout/${myHoldId}`}>
                  {fa.seatMap.resumeCta}
                </Link>
              </div>
            )}

            <h2 className="seat-panel__title" id="summary-heading">
              {fa.seatMap.summaryTitle}
            </h2>

            {selectedSeats.length === 0 ? (
              <p className="seat-panel__empty">{fa.seatMap.summaryEmpty}</p>
            ) : (
              <>
                <p className="seat-panel__count">{fa.seatMap.selectedCount(faCount(selectedSeats.length))}</p>
                <ul className="sel-list">
                  {selectedSeats.map((s) => (
                    <li className="sel-item" key={s.seat_id}>
                      <span className="sel-item__seat">
                        <span className="sel-item__badge" aria-hidden="true">
                          <SeatGlyph visual="selected" />
                        </span>
                        {faSeatShort(s.row, s.seat)}
                        {s.tier === 'vip' && <span className="vip-chip">{fa.seatMap.vip}</span>}
                      </span>
                      <span className="sel-item__price">
                        <span className="sel-item__tier">{tierCopy(s.tier)}</span>
                        {faToman(s.price)}
                      </span>
                      <button
                        type="button"
                        className="sel-item__remove icon-btn"
                        aria-label={fa.seatMap.removeSeatAria(faSeatShort(s.row, s.seat))}
                        onClick={() => toggleSeat(s)}
                      >
                        ×
                      </button>
                    </li>
                  ))}
                </ul>
                <div className="sel-total">
                  <span>{fa.seatMap.totalLabel}</span>
                  <strong>{faToman(total)}</strong>
                </div>
              </>
            )}

            {selectedSeats.length === 0 && <p className="seat-panel__hint">{fa.seatMap.summaryHint}</p>}

            {limitMsg && (
              <p className="form-error" role="alert">
                {limitMsg}
              </p>
            )}

            {!user && !booting && selectedSeats.length > 0 && (
              <p className="callout callout--info">{fa.seatMap.guestNotice}</p>
            )}

            <button
              type="button"
              className="btn btn--primary btn--block btn--lg seat-panel__cta"
              disabled={selectedSeats.length === 0 || creating || booting}
              onClick={onContinue}
            >
              {creating
                ? fa.seatMap.continueCreating
                : !user && !booting
                  ? fa.seatMap.continueGuest
                  : fa.seatMap.continue}
            </button>
          </aside>
        </div>
      )}
    </div>
  );
}

function firstSelectableId(map: SeatMapType): string {
  const free = map.seats.find((s) => s.state === 'available' && !s.held_by_me);
  return (free ?? map.seats[0])?.seat_id ?? 'R1-S1';
}
