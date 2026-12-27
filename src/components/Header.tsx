import { Moon, Sun } from 'lucide-react';
import { Link } from 'react-router-dom';
import { DISCORD_URL, SITE_URL } from '../lib/format';
import type { ThemeMode } from '../hooks/useTheme';

interface HeaderProps {
  theme: ThemeMode;
  onToggleTheme: () => void;
  showCatalogLink?: boolean;
}

export function Header({ theme, onToggleTheme, showCatalogLink = false }: HeaderProps) {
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
          {showCatalogLink && (
            <Link className="flx-link" to="/">
              Katalog
            </Link>
          )}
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
  );
}
