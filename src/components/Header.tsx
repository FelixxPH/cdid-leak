import { ExternalLink, Menu, Moon, Sun, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { NavLink, useLocation } from 'react-router-dom';
import type { ThemeMode } from '../hooks/useTheme';
import { DISCORD_URL, SITE_URL } from '../lib/format';
import { prefetchRoute } from '../lib/prefetch';

interface HeaderProps {
  theme: ThemeMode;
  onToggleTheme: () => void;
}

const NAV_ITEMS = [
  { to: '/', label: 'Mobil', end: true },
  { to: '/leaks', label: 'Leaks', end: false },
  { to: '/boxes', label: 'Box', end: false },
  { to: '/rims', label: 'Velg', end: false },
  { to: '/compare', label: 'Bandingkan', end: false },
  { to: '/freecam', label: 'Freecam', end: false },
] as const;

export function Header({ theme, onToggleTheme }: HeaderProps) {
  const location = useLocation();
  const [isScrolled, setIsScrolled] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuBtnRef = useRef<HTMLButtonElement>(null);
  const nextLabel = theme === 'dark' ? 'Terang' : 'Gelap';

  useEffect(() => {
    let rafId = 0;
    const sync = () => {
      rafId = 0;
      const scrolled = window.scrollY > 8;
      setIsScrolled((prev) => (prev !== scrolled ? scrolled : prev));
    };
    const onScroll = () => {
      if (rafId) return;
      rafId = window.requestAnimationFrame(sync);
    };
    sync();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', onScroll);
      if (rafId) window.cancelAnimationFrame(rafId);
    };
  }, []);

  useEffect(() => {
    setMenuOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!menuOpen) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setMenuOpen(false);
        menuBtnRef.current?.focus();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [menuOpen]);

  return (
    <>
      <header className={isScrolled ? 'flx-header is-scrolled' : 'flx-header'}>
        <nav className="wrap flx-navbar" aria-label="Navigasi utama">
          <a className="flx-brand" href={SITE_URL} aria-label="LixLabs">
            <img
              className="flx-logo"
              src="/logo-text.png"
              alt="LixLabs"
              width={88}
              height={26}
            />
          </a>

          <div className="desktop-nav-links">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                className={({ isActive }) => (isActive ? 'flx-nav-link is-active' : 'flx-nav-link')}
                to={item.to}
                end={item.end}
                onMouseEnter={() => prefetchRoute(item.to)}
                onFocus={() => prefetchRoute(item.to)}
              >
                {item.label}
              </NavLink>
            ))}
          </div>

          <div className="desktop-nav-actions">
            <button
              className="nav-icon-btn"
              type="button"
              onClick={onToggleTheme}
              aria-label={`Ubah ke tema ${nextLabel}`}
              title={`Ubah ke tema ${nextLabel}`}
            >
              <span key={theme} className="theme-icon-swap">
                {theme === 'dark' ? (
                  <Sun className="ico" strokeWidth={1.75} aria-hidden="true" />
                ) : (
                  <Moon className="ico" strokeWidth={1.75} aria-hidden="true" />
                )}
              </span>
            </button>

            <div className="nav-divider">
              <a
                className="btn btn-primary btn-sm"
                href={DISCORD_URL}
                target="_blank"
                rel="noopener noreferrer"
              >
                <span>Discord</span>
                <ExternalLink className="ico-xs" strokeWidth={1.75} aria-hidden="true" />
              </a>
            </div>
          </div>

          <div className="mobile-nav-actions">
            <button
              className="nav-icon-btn is-mobile"
              type="button"
              onClick={onToggleTheme}
              aria-label={`Ubah ke tema ${nextLabel}`}
            >
              <span key={theme} className="theme-icon-swap">
                {theme === 'dark' ? (
                  <Sun className="ico" strokeWidth={1.75} aria-hidden="true" />
                ) : (
                  <Moon className="ico" strokeWidth={1.75} aria-hidden="true" />
                )}
              </span>
            </button>

            <button
              ref={menuBtnRef}
              className="nav-menu-btn"
              type="button"
              onClick={() => setMenuOpen((prev) => !prev)}
              aria-label={menuOpen ? 'Tutup menu' : 'Buka menu'}
              aria-expanded={menuOpen}
              aria-controls="mobile-nav-drawer"
            >
              {menuOpen ? (
                <X className="ico-menu" strokeWidth={1.75} aria-hidden="true" />
              ) : (
                <Menu className="ico-menu" strokeWidth={1.75} aria-hidden="true" />
              )}
            </button>
          </div>
        </nav>
      </header>

      {menuOpen &&
        createPortal(
          <>
            <div
              className="mobile-drawer-backdrop"
              onClick={() => setMenuOpen(false)}
              aria-hidden="true"
            />
            <div
              id="mobile-nav-drawer"
              className="mobile-drawer"
              role="dialog"
              aria-modal="true"
              aria-label="Menu navigasi"
            >
              <div className="mobile-drawer-section">
                <span className="mobile-drawer-label">Menu</span>
                <div className="mobile-drawer-links">
                  {NAV_ITEMS.map((item) => (
                    <NavLink
                      key={item.to}
                      className={({ isActive }) =>
                        isActive ? 'mobile-drawer-link is-active' : 'mobile-drawer-link'
                      }
                      to={item.to}
                      end={item.end}
                      onTouchStart={() => prefetchRoute(item.to)}
                      onFocus={() => prefetchRoute(item.to)}
                      onClick={() => setMenuOpen(false)}
                    >
                      {item.label}
                    </NavLink>
                  ))}
                </div>
              </div>

              <div className="mobile-drawer-foot">
                <a
                  className="btn btn-primary mobile-drawer-cta"
                  href={DISCORD_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={() => setMenuOpen(false)}
                >
                  <span>Discord</span>
                  <ExternalLink className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
                </a>
              </div>
            </div>
          </>,
          document.body,
        )}
    </>
  );
}
