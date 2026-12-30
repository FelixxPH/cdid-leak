import { Download, Globe, Monitor, RefreshCw } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import lixlabsIcon from '../assets/lixlabs-icon.svg';

interface ReleaseArtifact {
  filename: string;
  url: string;
  available: boolean;
  sizeBytes: number;
  sha256: string;
}

interface ReleaseManifest {
  version: string;
  updatedAt: string | null;
  webController?: boolean;
  pc: ReleaseArtifact;
}

type LoadState = 'loading' | 'ready' | 'error';

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '';
  const mb = bytes / (1024 * 1024);
  return `${mb.toFixed(mb < 10 ? 1 : 0)} MB`;
}

// Design Read: Industrial Matte + Cobalt Blue single-screen download page for CDID Freecam Studio v2.0.0.
export function FreecamPage() {
  const [manifest, setManifest] = useState<ReleaseManifest | null>(null);
  const [loadState, setLoadState] = useState<LoadState>('loading');

  const loadManifest = useCallback(async () => {
    setLoadState('loading');
    try {
      const res = await fetch(`/downloads/release.json?t=${Date.now()}`, { cache: 'no-store' });
      if (!res.ok) throw new Error('HTTP error');
      const data = (await res.json()) as ReleaseManifest;
      if (!data?.pc) throw new Error('Invalid manifest');
      setManifest(data);
      setLoadState('ready');
    } catch {
      setLoadState('error');
    }
  }, []);

  useEffect(() => {
    document.title = 'Freecam Studio | CDID Leak - LixLabs';
    void loadManifest();
  }, [loadManifest]);

  const pc = manifest?.pc;
  const pcHref = pc?.available
    ? (() => {
        if (/[?&]h=/.test(pc.url)) return pc.url;
        const sep = pc.url.includes('?') ? '&' : '?';
        const parts = [`v=${encodeURIComponent(manifest?.version || 'latest')}`];
        if (pc.sha256) parts.push(`h=${pc.sha256.slice(0, 8)}`);
        return `${pc.url}${sep}${parts.join('&')}`;
      })()
    : '';
  const sizeText = pc?.available ? formatBytes(pc.sizeBytes) : '';
  const versionText = manifest?.version ? `v${manifest.version}` : '';
  const pcMeta = ['Installer Custom UI · Auto-Update', sizeText, versionText].filter(Boolean).join(' · ');

  return (
    <main id="main" className="wrap fc-main page-enter">
      <div className="fc-stage">
        <header className="fc-head">
          <div className="fc-title-row">
            <img className="fc-brand-mark" src={lixlabsIcon} alt="" width={24} height={38} aria-hidden="true" />
            <h1 className="hero-title">Freecam Studio</h1>
          </div>
          <p className="fc-sub">Kontrol kamera CDID langsung dari browser HP tanpa install aplikasi.</p>
        </header>

        <section className="fc-grid" aria-label="Unduhan">
          <div className="fc-item">
            <div className="fc-item-head">
              <Monitor className="fc-ico" strokeWidth={1.75} aria-hidden="true" />
              <div className="fc-item-copy">
                <h2 className="fc-item-title">Windows PC</h2>
                <span className="fc-item-meta tabular">{pcMeta}</span>
              </div>
            </div>

            <div className="fc-item-action">
              {loadState === 'loading' && <span className="fc-state">Memuat...</span>}
              {loadState === 'error' && <span className="fc-state is-error">Gagal memuat</span>}
              {loadState === 'ready' && pc?.available && (
                <a className="btn btn-primary fc-dl-btn" href={pcHref} download={pc.filename}>
                  <Download className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
                  <span>Unduh Installer</span>
                </a>
              )}
              {loadState === 'ready' && !pc?.available && (
                <span className="fc-state">Belum tersedia</span>
              )}
            </div>
          </div>

          <div className="fc-item">
            <div className="fc-item-head">
              <Globe className="fc-ico" strokeWidth={1.75} aria-hidden="true" />
              <div className="fc-item-copy">
                <h2 className="fc-item-title">Browser HP</h2>
                <span className="fc-item-meta">Android &amp; iOS · Chrome / Safari</span>
              </div>
            </div>

            <div className="fc-item-action">
              <span className="fc-state">Buka IP / Scan QR</span>
            </div>
          </div>
        </section>

        {loadState === 'error' && (
          <div className="fc-err" role="alert">
            <span>Gagal memuat status rilis.</span>
            <button className="btn btn-quiet btn-sm" type="button" onClick={() => void loadManifest()}>
              <RefreshCw className="ico-xs" strokeWidth={1.75} aria-hidden="true" />
              <span>Coba lagi</span>
            </button>
          </div>
        )}

        <ol className="fc-steps" aria-label="Cara pakai">
          <li className="fc-step">
            <span className="fc-step-n tabular">1</span>
            <span>Install di PC</span>
          </li>
          <li className="fc-step">
            <span className="fc-step-n tabular">2</span>
            <span>Buka IP / Scan QR di HP</span>
          </li>
          <li className="fc-step">
            <span className="fc-step-n tabular">3</span>
            <span>Tekan Start Cine</span>
          </li>
        </ol>
      </div>
    </main>
  );
}
