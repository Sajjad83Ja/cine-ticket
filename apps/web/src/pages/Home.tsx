import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, messageForError } from '../lib/api';
import { fa } from '../content/fa';
import { faDuration, faRatingValue } from '../lib/format';
import type { MovieSummary } from '../lib/types';
import { Hero } from '../components/Hero';
import { EmptyPanel, ErrorPanel, Loading, StarIcon } from '../components/ui';

export function Home() {
  const [movies, setMovies] = useState<MovieSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const ctrl = new AbortController();
    setError(null);
    api
      .movies(ctrl.signal)
      .then((res) => setMovies(res.movies))
      .catch((err) => {
        if (ctrl.signal.aborted) return;
        setError(messageForError(err));
      });
    return () => ctrl.abort();
  }, [attempt]);

  return (
    <>
      <div className="page-shell page-shell--wide">
        <Hero
          movies={movies}
          loading={movies === null && !error}
          error={error}
          onRetry={() => setAttempt((n) => n + 1)}
        />
      </div>

      <section className="page-shell section" id="movies" aria-labelledby="movies-heading">
        <header className="section__head">
          <h2 className="section__title" id="movies-heading">
            {fa.home.moviesTitle}
          </h2>
          <p className="section__sub">{fa.home.moviesSub}</p>
        </header>

        {error && !movies ? (
          <ErrorPanel message={error || fa.home.loadError} onRetry={() => setAttempt((n) => n + 1)} />
        ) : movies === null ? (
          <Loading />
        ) : movies.length === 0 ? (
          <EmptyPanel title={fa.home.emptyTitle} body={fa.home.emptyBody} />
        ) : (
          <ul className="movie-grid">
            {movies.map((m, i) => (
              <li key={m.id} className="movie-card" style={{ ['--card-i' as string]: i }}>
                <Link
                  to={`/movies/${m.id}`}
                  className="movie-card__link"
                  aria-label={fa.home.cardCta(m.title)}
                >
                  <div className="movie-card__poster">
                    <img
                      src={m.poster_url}
                      alt={fa.home.posterAlt(m.title)}
                      width={600}
                      height={900}
                      loading={i < 3 ? 'eager' : 'lazy'}
                      decoding="async"
                    />
                    <span className="movie-card__rating">
                      <StarIcon size={13} />
                      <span>{faRatingValue(m.rating)}</span>
                      <span className="sr-only">{fa.common.outOfFive(faRatingValue(m.rating))}</span>
                    </span>
                  </div>
                  <div className="movie-card__body">
                    <h3 className="movie-card__title">{m.title}</h3>
                    <p className="movie-card__meta">
                      <span>{m.genre}</span>
                      <span className="dot" aria-hidden="true" />
                      <span>{faDuration(m.duration_minutes)}</span>
                    </p>
                    <p className="movie-card__foot">
                      <span className="movie-card__cta">{fa.movie.chooseSeats}</span>
                    </p>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
