import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { fa } from '../content/fa';

export function Loading({ label = fa.common.loading, compact = false }: { label?: string; compact?: boolean }) {
  return (
    <div className={compact ? 'state state--compact' : 'state'} role="status" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      <p className="state__body">{label}</p>
    </div>
  );
}

export function ErrorPanel({
  title = fa.common.errorTitle,
  message,
  onRetry,
  children,
}: {
  title?: string;
  message?: string;
  onRetry?: () => void;
  children?: ReactNode;
}) {
  return (
    <div className="state state--error" role="alert">
      <span className="state__mark" aria-hidden="true">!</span>
      <h2 className="state__title">{title}</h2>
      <p className="state__body">{message ?? fa.common.genericError}</p>
      {onRetry && (
        <button type="button" className="btn btn--ghost" onClick={onRetry}>
          {fa.common.retry}
        </button>
      )}
      {children}
    </div>
  );
}

export function EmptyPanel({
  title,
  body,
  action,
}: {
  title: string;
  body: string;
  action?: { label: string; to: string };
}) {
  return (
    <div className="state state--empty">
      <span className="state__mark state__mark--empty" aria-hidden="true">
        <FilmIcon />
      </span>
      <h2 className="state__title">{title}</h2>
      <p className="state__body">{body}</p>
      {action && (
        <Link className="btn btn--primary" to={action.to}>
          {action.label}
        </Link>
      )}
    </div>
  );
}

export function PageHead({ title, sub, children }: { title: string; sub?: string; children?: ReactNode }) {
  return (
    <header className="page-head">
      <h1 className="page-head__title">{title}</h1>
      {sub && <p className="page-head__sub">{sub}</p>}
      {children}
    </header>
  );
}

export function FilmIcon({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" aria-hidden="true">
      <rect x="4" y="6" width="24" height="20" rx="4" stroke="currentColor" strokeWidth="1.6" />
      <path d="M4 11h24M4 21h24" stroke="currentColor" strokeWidth="1.2" strokeDasharray="2.5 3" />
      <path d="M12 6v20M20 6v20" stroke="currentColor" strokeWidth="1.2" />
    </svg>
  );
}

export function TicketIcon({ size = 22 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M3 8.5V6a1 1 0 0 1 1-1h16a1 1 0 0 1 1 1v2.5a2.5 2.5 0 0 0 0 5V18a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-4.5a2.5 2.5 0 0 0 0-5Z"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
      <path d="M15 5v2.5M15 10.75v2.5M15 16.5V19" stroke="currentColor" strokeWidth="1.6" strokeDasharray="1.5 2.5" />
    </svg>
  );
}

export function StarIcon({ size = 14 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="m12 2.6 2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.4l-5.8 3.1 1.1-6.5L2.6 9.4l6.5-.9L12 2.6Z"
        fill="currentColor"
      />
    </svg>
  );
}

export function ClockIcon({ size = 16 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeWidth="1.6" />
      <path d="M12 7.5V12l3 2" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}
