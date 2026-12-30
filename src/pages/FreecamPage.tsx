import { Download, Monitor, RefreshCw, Smartphone } from 'lucide-react';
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
  pc: ReleaseArtifact;
  android: ReleaseArtifact;
}

type LoadState = 'loading' | 'ready' | 'error';

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '';
  const mb = bytes / (1024 * 1024);
  return `${mb.toFixed(mb < 10 ? 1 : 0)} MB`;
}

// Design Read: Industrial Matte + Cobalt Blue single-screen download page for CDID players, dial ENERGY 2 / RHYTHM 2 / MOTION 1.
export function FreecamPage() {
  const [manifest, setManifest] = useState<ReleaseManifest | null>(null);
  const [loadState, setLoadState] = useState<LoadState>('loading');

  const loadManifest = useCallback(async () => {
    setLoadState('loading');
    try {
      const res = await fetch('/downloads/release.json', { cache: 'no-store' });
      if (!res.ok) throw new Error('HTTP error');
      const data = (await res.json()) as ReleaseManifest;
      if (!data?.pc || !data?.android) throw new Error('Invalid manifest');
      setManifest(data);
      setLoadState('ready');
    } catch {
      setLoadState('error');
    }
  }, []);

  useEffect(() => {
    document.title = 'Freecam Controller | CDID Leak - LixLabs';
    void loadManifest();
  }, [loadManifest]);

  const renderDownload = (
    kind: 'pc' | 'android',
    label: string,
    platformMeta: string,
    actionText: string,
    item: ReleaseArtifact | undefined,
  ) => {
    const Icon = kind === 'pc' ? Monitor : Smartphone;
    const sizeText = item?.available ? formatBytes(item.sizeBytes) : '';
    const versionText = manifest?.version ? `v${manifest.version}` : '';
    const metaParts = [platformMeta, sizeText, versionText].filter(Boolean);

    return (
      <div className="fc-item">
        <div className="fc-item-head">
          <Icon className="fc-ico" strokeWidth={1.75} aria-hidden="true" />
          <div className="fc-item-copy">
            <h2 className="fc-item-title">{label}</h2>
            <span className="fc-item-meta tabular">{metaParts.join(' · ')}</span>
          </div>
        </div>

        <div className="fc-item-action">
          {loadState === 'loading' && <span className="fc-state">Memuat...</span>}
          {loadState === 'error' && <span className="fc-state is-error">Gagal memuat</span>}
          {loadState === 'ready' && item?.available && (
            <a className="btn btn-primary fc-dl-btn" href={item.url} download={item.filename}>
              <Download className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
              <span>{actionText}</span>
            </a>
          )}
          {loadState === 'ready' && !item?.available && (
            <span className="fc-state">Belum tersedia</span>
          )}
        </div>
      </div>
    );
  };

  return (
    <main id="main" className="wrap fc-main page-enter">
      <div className="fc-stage">
        <header className="fc-head">
          <div className="fc-title-row">
            <img className="fc-brand-mark" src={lixlabsIcon} alt="" width={24} height={38} aria-hidden="true" />
            <h1 className="hero-title">Freecam Controller</h1>
          </div>
          <p className="fc-sub">Kontrol kamera CDID pakai gerak HP lewat Wi-Fi, USB, atau Bluetooth.</p>
        </header>

        <section className="fc-grid" aria-label="Unduhan">
          {renderDownload('pc', 'Windows PC', 'Windows Setup · 64-bit', 'Unduh Installer', manifest?.pc)}
          {renderDownload('android', 'Android', 'Android 7.0+', 'Unduh .apk', manifest?.android)}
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
            <span>Pasang PC & HP</span>
          </li>
          <li className="fc-step">
            <span className="fc-step-n tabular">2</span>
            <span>Wi-Fi / USB / BT</span>
          </li>
          <li className="fc-step">
            <span className="fc-step-n tabular">3</span>
            <span>Konek otomatis</span>
          </li>
        </ol>
      </div>
    </main>
  );
}
