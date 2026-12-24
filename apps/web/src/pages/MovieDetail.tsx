import { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api, ApiError, messageForError } from '../lib/api';
import { fa } from '../content/fa';
import {
  dayKeyOf,
  faCount,
  faList,
  faDateOf,
  faDuration,
  faRatingValue,
  faTimeOf,
  faTomanValue,
  faWeekdayDateOf,
} from '../lib/format';
import type { MovieDetail as MovieDetailType, Showtime } from '../lib/types';
import { EmptyPanel, ErrorPanel, Loading, StarIcon } from '../components/ui';

function groupShowtimes(showtimes: Showtime[]): { key: string; iso: string; items: Showtime[] }[] {
  const sorted = [...showtimes].filter((s) => !s.is_past).sort((a, b) => a.starts_at.localeCompare(b.starts_at));
  const map = new Map<string, Showtime[]>();
  for (const s of sorted) {
    const key = dayKeyOf(s.starts_at);
    const list = map.get(key);
    if (list) list.push(s);
    else map.set(key, [s]);
  }
  return [...map.entries()].map(([key, items]) => ({ key, iso: items[0].starts_at, items }));
}

export function MovieDetail() {
  const { id = '' } = useParams();
  const [movie, setMovie] = useState<MovieDetailType | null>(null);
  const [state, setState] = useState<'loading' | 'ready' | 'notfound' | 'error'>('loading');
  const [errorMsg, setErrorMsg] = useState('');
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!/^\d+$/.test(id)) {
      setState('notfound');
      return;
    }
    const ctrl = new AbortController();
    setState('loading');
    api
      .movie(id, ctrl.signal)
      .then((res) => {
        setMovie(res);
        setState('ready');
      })
      .catch((err) => {
        if (ctrl.signal.aborted) return;
        if (err instanceof ApiError && err.code === 'NOT_FOUND') setState('notfound');
        else {
          setErrorMsg(messageForError(err));
          setState('error');
        }
      });
    return () => ctrl.abort();
  }, [id, attempt]);

  useEffect(() => {
    document.title = movie ? `${movie.title} — ${fa.brand}` : fa.documentTitle;
    return () => {
      document.title = fa.documentTitle;
    };
  }, [movie]);

  const groups = useMemo(() => groupShowtimes(movie?.upcoming_showtimes ?? []), [movie]);

  if (state === 'loading') return <div className="page-shell"><Loading /></div>;
  if (state === 'notfound') {
    return (
      <div className="page-shell">
        <div className="state state--notfound">
          <span className="state__mark" aria-hidden="true">{fa.states.markQuestion}</span>
          <h1 className="state__title">{fa.movie.notFoundTitle}</h1>
          <p className="state__body">{fa.movie.notFoundBody}</p>
          <Link className="btn btn--primary" to="/">{fa.movie.notFoundCta}</Link>
        </div>
      </div>
    );
  }
  if (state === 'error' || !movie) {
    return (
      <div className="page-shell">
        <ErrorPanel message={errorMsg || fa.movie.loadError} onRetry={() => setAttempt((n) => n + 1)} />
      </div>
    );
  }

  return (
    <div className="page-shell movie-page">
      <Link to="/" className="back-link">
        <span aria-hidden="true">→</span>
        {fa.movie.backToList}
      </Link>

      <article className="movie-hero">
        <div className="movie-hero__poster">
          <img
            src={movie.poster_url}
            alt={fa.home.posterAlt(movie.title)}
            width={600}
            height={900}
            decoding="async"
          />
        </div>

        <div className="movie-hero__info">
          <p className="eyebrow">{movie.genre}</p>
          <h1 className="movie-hero__title">{movie.title}</h1>

          <div className="movie-hero__facts">
            <span className="rating-pill">
              <StarIcon size={15} />
              <span>{faRatingValue(movie.rating)}</span>
              <span className="sr-only">{fa.common.outOfFive(faRatingValue(movie.rating))}</span>
            </span>
            <span className="fact-chip">{faDuration(movie.duration_minutes)}</span>
            <span className="fact-chip">{movie.genre}</span>
          </div>

          <p className="movie-hero__synopsis">{movie.synopsis}</p>

          <dl className="movie-credits">
            <div className="movie-credits__item">
              <dt>{fa.movie.directorLabel}</dt>
              <dd>{movie.director}</dd>
            </div>
            <div className="movie-credits__item">
              <dt>{fa.movie.castLabel}</dt>
              <dd>{faList(movie.cast)}</dd>
            </div>
          </dl>

          <div className="movie-hero__cta">
            <a className="btn btn--primary btn--lg" href="#showtimes">
              {fa.movie.chooseSeats}
            </a>
          </div>
        </div>
      </article>

      <section className="section" id="showtimes" aria-labelledby="showtimes-heading">
        <header className="section__head">
          <h2 className="section__title" id="showtimes-heading">{fa.movie.showtimesTitle}</h2>
          <p className="section__sub">{fa.movie.showtimesSub}</p>
        </header>

        {groups.length === 0 ? (
          <EmptyPanel title={fa.movie.noShowtimesTitle} body={fa.movie.noShowtimesBody} />
        ) : (
          <div className="showtime-days">
            {groups.map((g) => (
              <section key={g.key} className="showtime-day" aria-labelledby={`day-${g.key}`}>
                <h3 className="showtime-day__title" id={`day-${g.key}`}>
                  <span className="showtime-day__weekday">{faWeekdayDateOf(g.iso)}</span>
                  <span className="showtime-day__full">{faDateOf(g.iso)}</span>
                </h3>
                <ul className="showtime-list">
                  {g.items.map((s) => {
                    const soldOut = s.available_seats <= 0;
                    const seatsText = fa.movie.seatsAvailable(faCount(s.available_seats));
                    return (
                      <li key={s.id}>
                        <Link
                          to={`/showtimes/${s.id}`}
                          className={`showtime-card${soldOut ? ' showtime-card--soldout' : ''}`}
                          aria-label={fa.movie.showtimeAria(
                            movie.title,
                            faWeekdayDateOf(s.starts_at),
                            faTimeOf(s.starts_at),
                            s.hall,
                            soldOut ? fa.movie.soldOut : seatsText,
                          )}
                        >
                          <span className="showtime-card__time">{faTimeOf(s.starts_at)}</span>
                          <span className="showtime-card__main">
                            <span className="showtime-card__hall">{s.hall}</span>
                            <span className="showtime-card__seats">
                              {soldOut ? fa.movie.soldOut : seatsText}
                            </span>
                          </span>
                          <span className="showtime-card__price">
                            {s.price_min === s.price_max
                              ? fa.movie.priceFrom(faTomanValue(s.price_min))
                              : fa.movie.priceRange(faTomanValue(s.price_min), faTomanValue(s.price_max))}
                          </span>
                          <span className="showtime-card__go" aria-hidden="true">
                            {fa.movie.chooseSeats}
                          </span>
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              </section>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
