import { BookOpen, CarFront, Gift, GitCompare, Moon, Sun } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import type { ThemeMode } from '../hooks/useTheme';
import { DISCORD_URL, SITE_URL } from '../lib/format';
import { prefetchRoute } from '../lib/prefetch';

interface HeaderProps {
  theme: ThemeMode;
  onToggleTheme: () => void;
}

const NAV_ITEMS = [
  { to: '/', label: 'Katalog', mobileLabel: 'Katalog', end: true, Icon: CarFront },
  { to: '/boxes', label: 'Box', mobileLabel: 'Box', end: false, Icon: Gift },
  { to: '/compare', label: 'Bandingkan', mobileLabel: 'Banding', end: false, Icon: GitCompare },
  { to: '/guide', label: 'Panduan', mobileLabel: 'Panduan', end: false, Icon: BookOpen },
] as const;

export function Header({ theme, onToggleTheme }: HeaderProps) {
  const nextLabel = theme === 'dark' ? 'Terang' : 'Gelap';

  return (
    <>
      <header className="flx-header">
        <div className="wrap">
          <a className="flx-brand" href={SITE_URL} aria-label="LixLabs">
            <img
              className="flx-logo"
              src="/logo-text.png"
              alt="LixLabs"
              width={88}
              height={20}
            />
          </a>
          <nav className="flx-nav" aria-label="Navigasi utama">
            <div className="desktop-nav-links">
              {NAV_ITEMS.map((item) => (
                <NavLink
                  key={item.to}
                  className={({ isActive }) => (isActive ? 'flx-link is-active' : 'flx-link')}
                  to={item.to}
                  end={item.end}
                  onMouseEnter={() => prefetchRoute(item.to)}
                  onFocus={() => prefetchRoute(item.to)}
                >
                  {item.label}
                </NavLink>
              ))}
            </div>
            <a
              className="flx-link"
              href={DISCORD_URL}
              target="_blank"
              rel="noopener noreferrer"
            >
              Discord
            </a>
            <button
              className="btn btn-quiet btn-sm"
              type="button"
              onClick={onToggleTheme}
              aria-label={`Ubah ke tema ${nextLabel}`}
            >
              {theme === 'dark' ? (
                <Sun className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
              ) : (
                <Moon className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
              )}
              <span className="hide-mobile">{nextLabel}</span>
            </button>
          </nav>
        </div>
      </header>

      <nav className="mobile-nav" aria-label="Navigasi bawah">
        {NAV_ITEMS.map(({ to, mobileLabel, end, Icon }) => (
          <NavLink
            key={to}
            className={({ isActive }) => (isActive ? 'mobile-nav-link is-active' : 'mobile-nav-link')}
            to={to}
            end={end}
            onTouchStart={() => prefetchRoute(to)}
            onFocus={() => prefetchRoute(to)}
          >
            <Icon className="ico" strokeWidth={1.75} aria-hidden="true" />
            <span>{mobileLabel}</span>
          </NavLink>
        ))}
      </nav>
    </>
  );
}
