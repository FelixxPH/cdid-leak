import { Moon, Sun } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import { DISCORD_URL, SITE_URL } from '../lib/format';
import type { ThemeMode } from '../hooks/useTheme';

interface HeaderProps {
  theme: ThemeMode;
  onToggleTheme: () => void;
}

export function Header({ theme, onToggleTheme }: HeaderProps) {
  const nextLabel = theme === 'dark' ? 'Terang' : 'Gelap';

  return (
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
          <NavLink
            className={({ isActive }) => (isActive ? 'flx-link is-active' : 'flx-link')}
            to="/"
            end
          >
            Katalog
          </NavLink>
          <NavLink
            className={({ isActive }) => (isActive ? 'flx-link is-active' : 'flx-link')}
            to="/boxes"
          >
            Box
          </NavLink>
          <NavLink
            className={({ isActive }) => (isActive ? 'flx-link is-active' : 'flx-link')}
            to="/compare"
          >
            Bandingkan
          </NavLink>
          <NavLink
            className={({ isActive }) => (isActive ? 'flx-link is-active' : 'flx-link')}
            to="/guide"
          >
            Panduan
          </NavLink>
          <a
            className="flx-link hide-mobile"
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
  );
}
