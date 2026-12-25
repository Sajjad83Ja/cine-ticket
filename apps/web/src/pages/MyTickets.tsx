import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, messageForError } from '../lib/api';
import { fa } from '../content/fa';
import { faCount, faSeatShort, faTimeOf, faToman, faWeekdayDateOf } from '../lib/format';
import type { Booking } from '../lib/types';
import { EmptyPanel, ErrorPanel, Loading, PageHead, TicketIcon } from '../components/ui';

export function MyTickets() {
  const [bookings, setBookings] = useState<Booking[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    document.title = `${fa.tickets.title} — ${fa.brand}`;
  }, []);

  useEffect(() => {
    const ctrl = new AbortController();
    setError(null);
    api
      .bookings(ctrl.signal)
      .then((res) => setBookings(res.bookings))
      .catch((err) => {
        if (ctrl.signal.aborted) return;
        setError(messageForError(err));
      });
    return () => ctrl.abort();
  }, [attempt]);

  return (
    <div className="page-shell">
      <PageHead title={fa.tickets.title} sub={fa.tickets.sub} />

      {error && !bookings ? (
        <ErrorPanel message={error || fa.tickets.loadError} onRetry={() => setAttempt((n) => n + 1)} />
      ) : bookings === null ? (
        <Loading />
      ) : bookings.length === 0 ? (
        <EmptyPanel
          title={fa.tickets.emptyTitle}
          body={fa.tickets.emptyBody}
          action={{ label: fa.tickets.emptyCta, to: '/' }}
        />
      ) : (
        <ul className="ticket-list">
          {bookings.map((b) => {
            const seats = b.seats.map((s) => faSeatShort(s.row, s.seat)).join(fa.common.seatSeparator);
            return (
              <li key={b.id} className="ticket-card">
                <div className="ticket-card__thumb">
                  <img src={b.movie.poster_url} alt={fa.home.posterAlt(b.movie.title)} width={120} height={180} loading="lazy" />
                </div>
                <div className="ticket-card__body">
                  <h2 className="ticket-card__title">{b.movie.title}</h2>
                  <p className="ticket-card__when">
                    <span>{faWeekdayDateOf(b.showtime.starts_at)}</span>
                    <span className="dot" aria-hidden="true" />
                    <span>{faTimeOf(b.showtime.starts_at)}</span>
                    <span className="dot" aria-hidden="true" />
                    <span>{b.showtime.hall}</span>
                  </p>
                  <dl className="ticket-card__dl">
                    <div>
                      <dt>{fa.tickets.seatsLabel}</dt>
                      <dd>{fa.tickets.seatsLine(faCount(b.seats.length), seats)}</dd>
                    </div>
                    <div>
                      <dt>{fa.tickets.totalLabel}</dt>
                      <dd>{faToman(b.total)}</dd>
                    </div>
                    <div>
                      <dt>{fa.tickets.ticketCodeLabel}</dt>
                      <dd>
                        <bdi dir="ltr" className="ltr ticket-code">
                          {b.ticket_code}
                        </bdi>
                      </dd>
                    </div>
                  </dl>
                  <Link className="btn btn--ghost btn--sm ticket-card__cta" to={`/bookings/${b.id}`}>
                    <TicketIcon size={16} />
                    {fa.tickets.viewTicket}
                  </Link>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
