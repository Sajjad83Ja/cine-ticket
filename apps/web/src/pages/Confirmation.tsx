import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api, ApiError, messageForError } from '../lib/api';
import { fa } from '../content/fa';
import { faCount, faSeatShort, faTimeOf, faToman, faWeekdayDateOf } from '../lib/format';
import type { Booking } from '../lib/types';
import { ErrorPanel, Loading, TicketIcon } from '../components/ui';

export function Confirmation() {
  const { id = '' } = useParams();
  const [booking, setBooking] = useState<Booking | null>(null);
  const [state, setState] = useState<'loading' | 'ready' | 'notfound' | 'error'>('loading');
  const [errorMsg, setErrorMsg] = useState('');
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!/^[0-9a-f]{32}$/.test(id)) {
      setState('notfound');
      return;
    }
    const ctrl = new AbortController();
    setState('loading');
    api
      .booking(id, ctrl.signal)
      .then((res) => {
        setBooking(res);
        setState('ready');
      })
      .catch((err) => {
        if (ctrl.signal.aborted) return;
        if (err instanceof ApiError && (err.code === 'NOT_FOUND' || err.code === 'VALIDATION_ERROR')) setState('notfound');
        else {
          setErrorMsg(messageForError(err));
          setState('error');
        }
      });
    return () => ctrl.abort();
  }, [id, attempt]);

  useEffect(() => {
    document.title = booking ? `${fa.booking.title} — ${fa.brand}` : fa.documentTitle;
    return () => {
      document.title = fa.documentTitle;
    };
  }, [booking]);

  if (state === 'loading') return <div className="page-shell"><Loading /></div>;
  if (state === 'notfound') {
    return (
      <div className="page-shell">
        <div className="state state--notfound">
          <span className="state__mark" aria-hidden="true">{fa.states.markQuestion}</span>
          <h1 className="state__title">{fa.booking.notFoundTitle}</h1>
          <p className="state__body">{fa.booking.notFoundBody}</p>
          <Link className="btn btn--primary" to="/tickets">{fa.booking.notFoundCta}</Link>
        </div>
      </div>
    );
  }
  if (state === 'error' || !booking) {
    return (
      <div className="page-shell">
        <ErrorPanel message={errorMsg || fa.booking.loadError} onRetry={() => setAttempt((n) => n + 1)} />
      </div>
    );
  }

  const seats = booking.seats.map((s) => faSeatShort(s.row, s.seat)).join(fa.common.seatSeparator);

  return (
    <div className="page-shell booking-page">
      <section className="booking-card ticket-stub booking-stub" aria-labelledby="booking-heading">
        <div className="ticket-stub__top booking-stub__top">
          <span className="booking-mark" aria-hidden="true">
            <TicketIcon size={30} />
          </span>
          <p className="eyebrow">{fa.booking.statusConfirmed}</p>
          <h1 className="booking-title" id="booking-heading">{fa.booking.title}</h1>
          <p className="booking-sub">{fa.booking.sub}</p>
          <p className="sr-only" role="status" aria-live="polite">{fa.booking.confirmedAnnounce}</p>
        </div>

        <div className="ticket-stub__tear" aria-hidden="true" />

        <div className="ticket-stub__bottom">
          <dl className="booking-details">
            <div className="booking-detail">
              <dt>{fa.booking.movieLabel}</dt>
              <dd>{booking.movie.title}</dd>
            </div>
            <div className="booking-detail">
              <dt>{fa.booking.hallLabel}</dt>
              <dd>{booking.showtime.hall}</dd>
            </div>
            <div className="booking-detail">
              <dt>{fa.booking.dateLabel}</dt>
              <dd>{faWeekdayDateOf(booking.showtime.starts_at)}</dd>
            </div>
            <div className="booking-detail">
              <dt>{fa.booking.timeLabel}</dt>
              <dd>{faTimeOf(booking.showtime.starts_at)}</dd>
            </div>
            <div className="booking-detail">
              <dt>{fa.booking.seatsLabel}</dt>
              <dd>
                {fa.booking.seatsLine(faCount(booking.seats.length), seats)}
              </dd>
            </div>
            <div className="booking-detail">
              <dt>{fa.booking.totalLabel}</dt>
              <dd>{faToman(booking.total)}</dd>
            </div>
          </dl>

          <div className="ticket-code-block">
            <span className="ticket-code-block__label">{fa.booking.ticketCodeLabel}</span>
            <bdi dir="ltr" className="ltr ticket-code ticket-code--big" aria-label={fa.booking.ticketAria(booking.ticket_code)}>
              {booking.ticket_code}
            </bdi>
          </div>
        </div>
      </section>

      <div className="booking-actions">
        <Link className="btn btn--primary btn--lg" to="/tickets">{fa.booking.viewTickets}</Link>
        <Link className="btn btn--ghost btn--lg" to={`/movies/${booking.movie.id}`}>{fa.booking.viewMovie}</Link>
        <Link className="btn btn--ghost btn--lg" to="/">{fa.booking.backHome}</Link>
      </div>

      <div className="booking-poster" aria-hidden="true">
        <img src={booking.movie.poster_url} alt="" width={300} height={450} loading="lazy" />
      </div>
    </div>
  );
}
