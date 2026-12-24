import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api, ApiError, messageForError } from '../lib/api';
import { fa } from '../content/fa';
import {
  faCount,
  faCountdown,
  faSeatIdShort,
  faSeatShort,
  faTimeOf,
  faToman,
  faTomanValue,
  faWeekdayDateOf,
} from '../lib/format';
import type { Hold, SeatTier, ShowtimeDetail } from '../lib/types';
import { ErrorPanel, Loading, TicketIcon } from '../components/ui';

const tierCopy = (t: SeatTier): string => (t === 'vip' ? fa.seatMap.tierVip : fa.seatMap.tierStandard);

export function Checkout() {
  const { holdId = '' } = useParams();
  const navigate = useNavigate();
  const validId = /^[0-9a-f]{32}$/.test(holdId);

  const [hold, setHold] = useState<Hold | null>(null);
  const [state, setState] = useState<'loading' | 'ready' | 'notfound' | 'error'>('loading');
  const [errorMsg, setErrorMsg] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [paying, setPaying] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [outcome, setOutcome] = useState<
    | null
    | { kind: 'expired' }
    | { kind: 'failed'; seats: string[] }
    | { kind: 'paid'; bookingId: string }
    | { kind: 'released' }
    | { kind: 'error'; message: string }
  >(null);
  const [remainingMs, setRemainingMs] = useState(0);
  const [liveMsg, setLiveMsg] = useState('');
  const [showtime, setShowtime] = useState<ShowtimeDetail | null>(null);
  const skewRef = useRef(0);
  const expiredAnnounced = useRef(false);

  const setSkewRef = (ms: number) => {
    skewRef.current = ms;
  };

  // Load hold (refresh-safe: resumes from the URL, AC-33).
  useEffect(() => {
    if (!validId) {
      setState('notfound');
      return;
    }
    const ctrl = new AbortController();
    setState('loading');
    api
      .hold(holdId, ctrl.signal)
      .then((res) => {
        setHold(res);
        setState('ready');
        // Hold carries no showtime details or server_time; pull them from the seat map
        // to show movie/hall/date and to correct the countdown for clock skew.
        api
          .seatMap(res.showtime_id)
          .then((sm) => {
            setSkewRef(new Date(sm.server_time).getTime() - Date.now());
            setShowtime(sm.showtime);
          })
          .catch(() => {
            /* optional context: checkout still works with local clock */
          });
      })
      .catch((err) => {
        if (ctrl.signal.aborted) return;
        if (err instanceof ApiError && err.code === 'NOT_FOUND') setState('notfound');
        else if (err instanceof ApiError && err.code === 'UNAUTHENTICATED') navigate(`/login?next=${encodeURIComponent(`/checkout/${holdId}`)}`, { replace: true });
        else {
          setErrorMsg(messageForError(err));
          setState('error');
        }
      });
    return () => ctrl.abort();
  }, [holdId, validId, attempt, navigate]);

  useEffect(() => {
    document.title = `${fa.checkout.title} — ${fa.brand}`;
    return () => {
      document.title = fa.documentTitle;
    };
  }, []);

  // Live countdown against the server-corrected clock (skew from the seat map's server_time).
  useEffect(() => {
    if (!hold) return;
    const tick = () => {
      const serverNow = Date.now() + skewRef.current;
      const left = new Date(hold.expires_at).getTime() - serverNow;
      setRemainingMs(Math.max(0, left));
      if (left <= 0 && !expiredAnnounced.current) {
        expiredAnnounced.current = true;
        setOutcome((cur) => cur ?? { kind: 'expired' });
        setLiveMsg(fa.checkout.expiredAnnounce);
      }
    };
    tick();
    const t = window.setInterval(tick, 250);
    return () => window.clearInterval(t);
  }, [hold, showtime]);

  const breakdown = useMemo(() => {
    if (!hold) return [];
    const byTier = new Map<SeatTier, { count: number; unit: number; sum: number }>();
    for (const s of hold.seats) {
      const entry = byTier.get(s.tier) ?? { count: 0, unit: s.price, sum: 0 };
      entry.count += 1;
      entry.unit = s.price;
      entry.sum += s.price;
      byTier.set(s.tier, entry);
    }
    return [...byTier.entries()].map(([tier, v]) => ({ tier, ...v }));
  }, [hold]);

  const goToMap = useCallback(() => {
    if (hold) navigate(`/showtimes/${hold.showtime_id}`);
    else navigate('/');
  }, [hold, navigate]);

  const onPay = async () => {
    if (!hold || paying || outcome) return;
    setPaying(true);
    setOutcome(null);
    setLiveMsg(fa.checkout.payingAnnounce);
    try {
      const booking = await api.payHold(hold.id);
      setLiveMsg(fa.checkout.paySuccess);
      navigate(`/bookings/${booking.id}`, { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        switch (err.code) {
          case 'PAYMENT_FAILED':
            setOutcome({ kind: 'failed', seats: err.details.released_seats ?? [] });
            setLiveMsg(fa.checkout.failedAnnounce);
            break;
          case 'HOLD_EXPIRED':
            expiredAnnounced.current = true;
            setOutcome({ kind: 'expired' });
            setLiveMsg(fa.checkout.expiredAnnounce);
            break;
          case 'HOLD_ALREADY_PAID':
            if (err.details.booking_id) {
              setOutcome({ kind: 'paid', bookingId: err.details.booking_id });
              navigate(`/bookings/${err.details.booking_id}`, { replace: true });
            } else {
              setOutcome({ kind: 'paid', bookingId: hold.booking_id ?? '' });
            }
            break;
          case 'SEAT_TAKEN':
            setOutcome({ kind: 'error', message: err.userMessage });
            setLiveMsg(err.userMessage);
            break;
          case 'UNAUTHENTICATED':
            navigate(`/login?next=${encodeURIComponent(`/checkout/${hold.id}`)}`, { replace: true });
            break;
          default:
            setOutcome({ kind: 'error', message: err.userMessage });
            setLiveMsg(err.userMessage);
        }
      } else {
        setOutcome({ kind: 'error', message: fa.checkout.payError });
        setLiveMsg(fa.checkout.payError);
      }
    } finally {
      setPaying(false);
    }
  };

  const onCancel = async () => {
    if (!hold || cancelling || outcome) return;
    setCancelling(true);
    setOutcome(null);
    try {
      await api.releaseHold(hold.id);
      setLiveMsg(fa.checkout.cancelConfirm);
      navigate(`/showtimes/${hold.showtime_id}`, { replace: true });
    } catch (err) {
      if (err instanceof ApiError && err.code === 'HOLD_ALREADY_PAID') {
        if (err.details.booking_id) navigate(`/bookings/${err.details.booking_id}`, { replace: true });
        else setOutcome({ kind: 'paid', bookingId: hold.booking_id ?? '' });
      } else {
        setOutcome({ kind: 'error', message: messageForError(err) || fa.checkout.cancelError });
      }
    } finally {
      setCancelling(false);
    }
  };

  if (state === 'loading') {
    return (
      <div className="page-shell">
        <Loading />
      </div>
    );
  }
  if (state === 'notfound' || !hold) {
    if (state === 'error') {
      return (
        <div className="page-shell">
          <ErrorPanel message={errorMsg || fa.checkout.loadError} onRetry={() => setAttempt((n) => n + 1)} />
        </div>
      );
    }
    return (
      <div className="page-shell">
        <div className="state state--notfound">
          <span className="state__mark" aria-hidden="true">{fa.states.markQuestion}</span>
          <h1 className="state__title">{fa.checkout.notFoundTitle}</h1>
          <p className="state__body">{fa.checkout.notFoundBody}</p>
          <Link className="btn btn--primary" to="/">{fa.checkout.notFoundCta}</Link>
        </div>
      </div>
    );
  }

  // A hold fetched in a non-active status (page refresh after paying/cancelling/expiring).
  const holdInactive =
    hold.status !== 'active' && !outcome
      ? hold.status === 'paid'
        ? ({ kind: 'paid', bookingId: hold.booking_id ?? '' } as const)
        : hold.status === 'expired'
          ? ({ kind: 'expired' } as const)
          : hold.status === 'failed'
            ? ({ kind: 'failed', seats: [] } as const)
            : ({ kind: 'released' } as const)
      : null;
  const view = outcome ?? holdInactive;
  const countdown = faCountdown(remainingMs);

  // Display-only seat context: GET /holds/{id} does not include showtime details, so show seats + total
  // and link back to the map for the showtime. (Contract: Hold carries showtime_id + seats + total only.)
  return (
    <div className="page-shell checkout-page">
      <header className="page-head">
        <h1 className="page-head__title">{fa.checkout.title}</h1>
        <p className="page-head__sub">{fa.checkout.sub}</p>
      </header>

      <div className="checkout-layout">
        <section className="checkout-stub ticket-stub" aria-labelledby="checkout-seats-heading">
          <div className="ticket-stub__top">
            <p className="ticket-stub__label">{fa.checkout.holdInfo}</p>
            {showtime && (
              <dl className="checkout-when">
                <div>
                  <dt>{fa.checkout.movieLabel}</dt>
                  <dd>{showtime.movie_title}</dd>
                </div>
                <div>
                  <dt>{fa.checkout.hallLabel}</dt>
                  <dd>{showtime.hall}</dd>
                </div>
                <div>
                  <dt>{fa.checkout.dateLabel}</dt>
                  <dd>{faWeekdayDateOf(showtime.starts_at)}</dd>
                </div>
                <div>
                  <dt>{fa.checkout.timeLabel}</dt>
                  <dd>{faTimeOf(showtime.starts_at)}</dd>
                </div>
              </dl>
            )}
            <p className="ticket-stub__seats-title" id="checkout-seats-heading">
              {fa.checkout.seatsTitle}
            </p>
            <ul className="hold-seat-list">
              {hold.seats.map((s) => (
                <li key={s.seat_id} className="hold-seat">
                  <span className="hold-seat__name">
                    {faSeatShort(s.row, s.seat)}
                    {s.tier === 'vip' && <span className="vip-chip">{fa.seatMap.vip}</span>}
                  </span>
                  <span className="hold-seat__price">{faToman(s.price)}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="ticket-stub__tear" aria-hidden="true" />
          <div className="ticket-stub__bottom">
            <p className="ticket-stub__label">{fa.checkout.breakdownTitle}</p>
            <ul className="breakdown-list">
              {breakdown.map((b) => (
                <li key={b.tier} className="breakdown-row">
                  <span>{fa.checkout.tierLine(tierCopy(b.tier), faCount(b.count), faTomanValue(b.unit))}</span>
                  <span>{faToman(b.sum)}</span>
                </li>
              ))}
            </ul>
            <div className="sel-total sel-total--big">
              <span>{fa.checkout.totalLabel}</span>
              <strong>{faToman(hold.total)}</strong>
            </div>
          </div>
        </section>

        <aside className="checkout-side">
          {view ? (
            <div className="checkout-outcome" aria-live="assertive">
              {view.kind === 'expired' && (
                <div className="state state--notfound">
                  <span className="state__mark" aria-hidden="true">{fa.states.markExpired}</span>
                  <h2 className="state__title">{fa.checkout.expiredTitle}</h2>
                  <p className="state__body">{fa.checkout.expiredBody}</p>
                  <button type="button" className="btn btn--primary btn--lg" onClick={goToMap}>
                    {fa.checkout.expiredCta}
                  </button>
                </div>
              )}
              {view.kind === 'failed' && (
                <div className="state state--error">
                  <span className="state__mark" aria-hidden="true">{fa.states.markError}</span>
                  <h2 className="state__title">{fa.checkout.failedTitle}</h2>
                  <p className="state__body">{fa.checkout.failedBody}</p>
                  {view.seats.length > 0 && (
                    <p className="state__body">{fa.checkout.failedSeats(view.seats.map(faSeatIdShort).join(fa.common.seatSeparator))}</p>
                  )}
                  <button type="button" className="btn btn--primary btn--lg" onClick={goToMap}>
                    {fa.checkout.failedCta}
                  </button>
                </div>
              )}
              {view.kind === 'paid' && (
                <div className="state state--success">
                  <span className="state__mark state__mark--ok" aria-hidden="true">{fa.states.markOk}</span>
                  <h2 className="state__title">{fa.checkout.alreadyPaidTitle}</h2>
                  <p className="state__body">{fa.checkout.alreadyPaidBody}</p>
                  <Link className="btn btn--primary btn--lg" to={view.bookingId ? `/bookings/${view.bookingId}` : '/tickets'}>
                    {fa.checkout.alreadyPaidCta}
                  </Link>
                </div>
              )}
              {view.kind === 'released' && (
                <div className="state">
                  <span className="state__mark" aria-hidden="true">{fa.states.markBack}</span>
                  <h2 className="state__title">{fa.checkout.releasedTitle}</h2>
                  <p className="state__body">{fa.checkout.releasedBody}</p>
                  <button type="button" className="btn btn--primary btn--lg" onClick={goToMap}>
                    {fa.checkout.releasedCta}
                  </button>
                </div>
              )}
              {view.kind === 'error' && (
                <div className="state state--error">
                  <span className="state__mark" aria-hidden="true">{fa.states.markError}</span>
                  <h2 className="state__title">{fa.common.errorTitle}</h2>
                  <p className="state__body">{view.message}</p>
                  <button type="button" className="btn btn--primary" onClick={goToMap}>
                    {fa.checkout.failedCta}
                  </button>
                </div>
              )}
            </div>
          ) : (
            <>
              <div className="countdown-card" role="timer" aria-live="off" aria-label={fa.checkout.countdownAria(countdown)}>
                <span className="countdown-card__label">{fa.checkout.countdownLabel}</span>
                <span className={`countdown-card__time${remainingMs <= 60000 ? ' countdown-card__time--low' : ''}`}>
                  {countdown}
                </span>
                <span className="countdown-card__bar" aria-hidden="true">
                  <span style={{ transform: `scaleX(${Math.min(1, remainingMs / 600000)})` }} />
                </span>
              </div>

              <p className="checkout-paid-note">
                <TicketIcon size={18} />
                {fa.checkout.demoNote}
              </p>

              <button
                type="button"
                className="btn btn--primary btn--block btn--lg checkout-pay"
                onClick={onPay}
                disabled={paying || cancelling || remainingMs <= 0}
              >
                {paying ? fa.checkout.paying : fa.checkout.pay}
              </button>
              <button
                type="button"
                className="btn btn--ghost btn--block checkout-cancel"
                onClick={onCancel}
                disabled={paying || cancelling}
              >
                {cancelling ? fa.checkout.cancelling : fa.checkout.cancel}
              </button>
            </>
          )}
          <p className="sr-only" aria-live="polite" role="status">
            {liveMsg}
          </p>
        </aside>
      </div>
    </div>
  );
}
