import { DISCORD_URL, SITE_URL } from '../lib/format';

export function Footer() {
  return (
    <footer className="flx-footer">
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
        <div className="flx-foot-right">
          <a
            className="flx-link"
            href={DISCORD_URL}
            target="_blank"
            rel="noopener noreferrer"
          >
            Discord
          </a>
          <span>Tidak berafiliasi dengan Roblox maupun CDID.</span>
        </div>
      </div>
    </footer>
  );
}
