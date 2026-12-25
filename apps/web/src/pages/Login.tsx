import { useEffect, useState, type FormEvent } from 'react';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { ApiError, messageForError } from '../lib/api';
import { safeNext, useAuth } from '../lib/auth';
import { fa } from '../content/fa';

export function Login() {
  const { login, user, booting } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [params] = useSearchParams();
  const next = params.get('next');
  const fromState = (location.state as { next?: string } | null)?.next;
  const target = safeNext(next ?? fromState ?? null, '/tickets');

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const notice = (location.state as { notice?: string } | null)?.notice;

  useEffect(() => {
    document.title = `${fa.auth.loginTitle} — ${fa.brand}`;
  }, []);

  // Already signed in: go straight to the requested page.
  useEffect(() => {
    if (!booting && user) navigate(target, { replace: true });
  }, [booting, user, navigate, target]);

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!email.trim() || !password) {
      setError(fa.auth.emailRequired);
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await login({ email: email.trim(), password });
      navigate(target, { replace: true });
    } catch (err) {
      if (err instanceof ApiError && err.code === 'INVALID_CREDENTIALS') setError(fa.auth.loginFailed);
      else if (err instanceof ApiError && err.code === 'RATE_LIMITED') setError(fa.errors.RATE_LIMITED);
      else if (err instanceof ApiError && err.code === 'UNAUTHENTICATED') setError(fa.auth.loginFailed);
      else setError(messageForError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const registerLink = next ? `/register?next=${encodeURIComponent(next)}` : '/register';

  return (
    <div className="page-shell auth-page">
      <div className="auth-card">
        <header className="auth-card__head">
          <p className="eyebrow">{fa.auth.loginHeadingLabel}</p>
          <h1 className="auth-card__title">{fa.auth.loginTitle}</h1>
          <p className="auth-card__sub">{fa.auth.loginSub}</p>
        </header>

        {(notice || next) && (
          <p className="callout callout--info" role="status">
            {notice ?? fa.auth.loginNextNotice}
          </p>
        )}

        <form className="form" onSubmit={onSubmit} noValidate>
          <div className="field">
            <label htmlFor="login-email" className="field__label">{fa.auth.emailLabel}</label>
            <input
              id="login-email"
              className="input"
              type="email"
              name="email"
              autoComplete="email"
              inputMode="email"
              dir="ltr"
              placeholder={fa.auth.emailPlaceholder}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              aria-invalid={error ? true : undefined}
            />
          </div>

          <div className="field">
            <label htmlFor="login-password" className="field__label">{fa.auth.passwordLabel}</label>
            <input
              id="login-password"
              className="input"
              type="password"
              name="password"
              autoComplete="current-password"
              placeholder={fa.auth.passwordPlaceholder}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>

          {error && (
            <p className="form-error" role="alert">
              {error}
            </p>
          )}

          <button type="submit" className="btn btn--primary btn--block btn--lg" disabled={submitting}>
            {submitting ? fa.auth.loginSubmitting : fa.auth.loginSubmit}
          </button>
        </form>

        <p className="auth-card__alt">
          {fa.auth.noAccount} <Link to={registerLink} className="text-link">{fa.auth.goRegister}</Link>
        </p>
      </div>
    </div>
  );
}
