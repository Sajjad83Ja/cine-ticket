import { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { fa } from '../content/fa';

export function NotFound() {
  useEffect(() => {
    document.title = `${fa.notFound.title} — ${fa.brand}`;
  }, []);
  return (
    <div className="page-shell">
      <div className="state state--notfound">
        <span className="state__mark" aria-hidden="true">{fa.states.markQuestion}</span>
        <h1 className="state__title">{fa.notFound.title}</h1>
        <p className="state__body">{fa.notFound.body}</p>
        <Link className="btn btn--primary btn--lg" to="/">{fa.notFound.cta}</Link>
      </div>
    </div>
  );
}
