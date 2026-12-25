import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ApiError, messageForError } from '../lib/api';
import { safeNext, useAuth } from '../lib/auth';
import { fa } from '../content/fa';

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function Register() {
  const { register, user, booting } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const next = params.get('next');
  const target = safeNext(next, '/tickets');

  const [displayName, setDisplayName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fieldErrors, setFieldErrors] = useState<{ name?: string; email?: string; password?: string }>({});
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    document.title = `${fa.auth.registerTitle} — ${fa.brand}`;
  }, []);

  useEffect(() => {
    if (!booting && user) navigate(target, { replace: true });
  }, [booting, user, navigate, target]);

  const validate = () => {
    const errs: { name?: string; email?: string; password?: string } = {};
    const name = displayName.trim();
    const mail = email.trim();
    if (!name) errs.name = fa.auth.nameRequired;
    else if (name.length > 60) errs.name = fa.auth.nameTooLong;
    if (!mail) errs.email = fa.auth.emailRequired;
    else if (!EMAIL_RE.test(mail)) errs.email = fa.auth.emailInvalid;
    if (!password) errs.password = fa.auth.passwordRequired;
    else if (password.length < 8) errs.password = fa.auth.passwordShort;
    else if (password.length > 128) errs.password = fa.auth.passwordTooLong;
    return errs;
  };

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const errs = validate();
    setFieldErrors(errs);
    if (Object.keys(errs).length > 0) {
      setError(null);
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await register({ display_name: displayName.trim(), email: email.trim(), password });
      navigate(target, { replace: true });
    } catch (err) {
      if (err instanceof ApiError && err.code === 'EMAIL_TAKEN') setError(fa.errors.EMAIL_TAKEN);
      else if (err instanceof ApiError && err.code === 'VALIDATION_ERROR') {
        if (err.details.field === 'password') setError(fa.auth.passwordShort);
        else if (err.details.field === 'email') setError(fa.auth.emailInvalid);
        else if (err.details.field === 'display_name') setError(fa.auth.nameRequired);
        else setError(fa.errors.VALIDATION_ERROR);
      } else if (err instanceof ApiError && err.code === 'RATE_LIMITED') setError(fa.errors.RATE_LIMITED);
      else setError(messageForError(err) || fa.auth.registerFailed);
    } finally {
      setSubmitting(false);
    }
  };

  const loginLink = next ? `/login?next=${encodeURIComponent(next)}` : '/login';

  return (
    <div className="page-shell auth-page">
      <div className="auth-card">
        <header className="auth-card__head">
          <p className="eyebrow">{fa.auth.registerHeadingLabel}</p>
          <h1 className="auth-card__title">{fa.auth.registerTitle}</h1>
          <p className="auth-card__sub">{fa.auth.registerSub}</p>
        </header>

        {next && (
          <p className="callout callout--info" role="status">
            {fa.auth.registerNextNotice}
          </p>
        )}

        <form className="form" onSubmit={onSubmit} noValidate>
          <div className="field">
            <label htmlFor="reg-name" className="field__label">{fa.auth.nameLabel}</label>
            <input
              id="reg-name"
              className="input"
              type="text"
              name="display_name"
              autoComplete="name"
              maxLength={60}
              placeholder={fa.auth.namePlaceholder}
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              required
              aria-invalid={fieldErrors.name ? true : undefined}
              aria-describedby={fieldErrors.name ? 'reg-name-err' : undefined}
            />
            {fieldErrors.name && (
              <p className="field__error" id="reg-name-err">{fieldErrors.name}</p>
            )}
          </div>

          <div className="field">
            <label htmlFor="reg-email" className="field__label">{fa.auth.emailLabel}</label>
            <input
              id="reg-email"
              className="input"
              type="email"
              name="email"
              autoComplete="email"
              inputMode="email"
              dir="ltr"
              maxLength={254}
              placeholder={fa.auth.emailPlaceholder}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              aria-invalid={fieldErrors.email ? true : undefined}
              aria-describedby={fieldErrors.email ? 'reg-email-err' : 'reg-email-note'}
            />
            {fieldErrors.email && (
              <p className="field__error" id="reg-email-err">{fieldErrors.email}</p>
            )}
            <p className="field__hint" id="reg-email-note">{fa.auth.emailNote}</p>
          </div>

          <div className="field">
            <label htmlFor="reg-password" className="field__label">{fa.auth.passwordLabel}</label>
            <input
              id="reg-password"
              className="input"
              type="password"
              name="password"
              autoComplete="new-password"
              minLength={8}
              maxLength={128}
              placeholder={fa.auth.passwordPlaceholder}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              aria-invalid={fieldErrors.password ? true : undefined}
              aria-describedby={fieldErrors.password ? 'reg-password-err' : 'reg-password-hint'}
            />
            {fieldErrors.password ? (
              <p className="field__error" id="reg-password-err">{fieldErrors.password}</p>
            ) : (
              <p className="field__hint" id="reg-password-hint">{fa.auth.passwordHint}</p>
            )}
          </div>

          {error && (
            <p className="form-error" role="alert">
              {error}
            </p>
          )}

          <button type="submit" className="btn btn--primary btn--block btn--lg" disabled={submitting}>
            {submitting ? fa.auth.registerSubmitting : fa.auth.registerSubmit}
          </button>
        </form>

        <p className="auth-card__alt">
          {fa.auth.haveAccount} <Link to={loginLink} className="text-link">{fa.auth.goLogin}</Link>
        </p>
      </div>
    </div>
  );
}
