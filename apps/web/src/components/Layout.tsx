import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { useEffect, useState } from 'react';
import { fa } from '../content/fa';
import { useAuth } from '../lib/auth';
import { TicketIcon } from './ui';

export function Layout() {
  const { user, booting, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [signingOut, setSigningOut] = useState(false);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [location.pathname]);

  const onLogout = async () => {
    setSigningOut(true);
    // Leave protected routes first so clearing the user does not trigger a login redirect.
    navigate('/', { replace: true });
    try {
      await logout();
    } finally {
      setSigningOut(false);
    }
  };

  const navClass = ({ isActive }: { isActive: boolean }) => (isActive ? 'nav-link nav-link--active' : 'nav-link');

  return (
    <>
      <a className="skip-link" href="#main">
        {fa.skipToContent}
      </a>
      <header className="site-header">
        <div className="site-header__inner">
          <NavLink to="/" className="brand" aria-label={fa.brand}>
            <span className="brand__mark" aria-hidden="true">
              <TicketIcon size={20} />
            </span>
            <span className="brand__name">{fa.brand}</span>
          </NavLink>

          <nav className="site-nav" aria-label={fa.nav.mainLabel}>
            <NavLink to="/" end className={navClass}>
              {fa.nav.home}
            </NavLink>
            {user && (
              <NavLink to="/tickets" className={navClass}>
                {fa.nav.tickets}
              </NavLink>
            )}
            <div className="site-nav__auth">
              {booting ? (
                <span className="nav-link nav-link--ghost" aria-hidden="true">
                  •••
                </span>
              ) : user ? (
                <>
                  <span className="nav-user" title={fa.nav.userGreeting(user.display_name)}>
                    <span className="nav-user__dot" aria-hidden="true" />
                    <span className="nav-user__name">{user.display_name}</span>
                  </span>
                  <button type="button" className="nav-link nav-link--button" onClick={onLogout} disabled={signingOut}>
                    {fa.nav.logout}
                  </button>
                </>
              ) : (
                <>
                  <NavLink to="/login" className={navClass}>
                    {fa.nav.login}
                  </NavLink>
                  <NavLink to="/register" className="btn btn--primary btn--sm">
                    {fa.nav.register}
                  </NavLink>
                </>
              )}
            </div>
          </nav>
        </div>
      </header>

      <main id="main" className="site-main" tabIndex={-1}>
        <Outlet />
      </main>

      <footer className="site-footer">
        <div className="site-footer__inner">
          <span className="site-footer__brand">{fa.brand}</span>
          <p className="site-footer__note">{fa.footer.note}</p>
          <p className="site-footer__credit">{fa.footer.credit}</p>
        </div>
      </footer>
    </>
  );
}
