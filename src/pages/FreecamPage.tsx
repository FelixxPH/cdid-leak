import { Check, Copy, Download, RefreshCw } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import lixlabsIcon from '../assets/lixlabs-icon.svg';
import { copyText } from '../lib/format';

type PlatformKey = 'windows' | 'macos' | 'linux';

interface ReleaseArtifact {
  filename: string;
  url: string;
  available: boolean;
  sizeBytes: number;
  sha256: string;
  format?: string;
  arch?: string;
}

interface ReleaseManifest {
  version: string;
  updatedAt: string | null;
  webController?: boolean;
  pc: ReleaseArtifact;
  platforms?: {
    windows?: ReleaseArtifact;
    macos?: ReleaseArtifact;
    linux?: ReleaseArtifact;
  };
}

type LoadState = 'loading' | 'ready' | 'error';

const PLATFORM_META: Record<
  PlatformKey,
  {
    label: string;
    cta: string;
    fallbackFormat: string;
    fallbackArch: string;
    runNote: string;
  }
> = {
  windows: {
    label: 'Windows',
    cta: 'Unduh untuk Windows',
    fallbackFormat: 'Installer .exe',
    fallbackArch: 'x64',
    runNote: 'Jalankan installer, lalu buka CDID Freecam Studio dan scan QR dari HP di Wi-Fi yang sama.',
  },
  macos: {
    label: 'macOS',
    cta: 'Unduh untuk macOS',
    fallbackFormat: 'Paket .zip',
    fallbackArch: 'Apple Silicon & Intel',
    runNote: 'Ekstrak arsip, jalankan Start CDID Freecam.command (atau bash install-macos.sh), lalu izinkan Aksesibilitas.',
  },
  linux: {
    label: 'Linux',
    cta: 'Unduh untuk Linux',
    fallbackFormat: 'Arsip .tar.gz',
    fallbackArch: 'x86_64 & ARM64',
    runNote: 'Ekstrak arsip lalu jalankan start-cdid-freecam.sh. Disarankan memasang xdotool (X11) atau ydotool (Wayland).',
  },
};

const PLATFORM_ORDER: PlatformKey[] = ['windows', 'macos', 'linux'];

function detectUserPlatform(): PlatformKey {
  if (typeof navigator === 'undefined') return 'windows';
  const ua = `${navigator.userAgent || ''} ${navigator.platform || ''}`.toLowerCase();
  if (ua.includes('mac') || ua.includes('darwin')) return 'macos';
  if (ua.includes('linux') && !ua.includes('android')) return 'linux';
  return 'windows';
}

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '';
  if (bytes < 1024 * 1024) {
    return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  }
  const mb = bytes / (1024 * 1024);
  return `${mb.toFixed(mb < 10 ? 1 : 0)} MB`;
}

function formatDateId(iso: string | null): string {
  if (!iso) return '';
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return '';
  return new Intl.DateTimeFormat('id-ID', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(dt);
}

function buildDownloadHref(artifact: ReleaseArtifact, version: string): string {
  if (/[?&]h=/.test(artifact.url)) return artifact.url;
  const sep = artifact.url.includes('?') ? '&' : '?';
  const parts = [`v=${encodeURIComponent(version || 'latest')}`];
  if (artifact.sha256) parts.push(`h=${artifact.sha256.slice(0, 8)}`);
  return `${artifact.url}${sep}${parts.join('&')}`;
}

function getPlatformArtifact(manifest: ReleaseManifest | null, key: PlatformKey): ReleaseArtifact | null {
  if (!manifest) return null;
  if (manifest.platforms?.[key]) return manifest.platforms[key] ?? null;
  if (key === 'windows') return manifest.pc ?? null;
  return null;
}

// Design Read: Industrial Matte + Cobalt Blue open-canvas release page (ENERGY 2 / RHYTHM 2 / MOTION 1).
export function FreecamPage() {
  const [manifest, setManifest] = useState<ReleaseManifest | null>(null);
  const [loadState, setLoadState] = useState<LoadState>('loading');
  const [activePlatform, setActivePlatform] = useState<PlatformKey>(() => detectUserPlatform());
  const [copiedHashKey, setCopiedHashKey] = useState<PlatformKey | null>(null);
  const tabRefs = useRef<Partial<Record<PlatformKey, HTMLButtonElement | null>>>({});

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

  const handleCopyHash = useCallback(async (key: PlatformKey, sha256: string) => {
    const ok = await copyText(sha256);
    if (!ok) return;
    setCopiedHashKey(key);
    window.setTimeout(() => {
      setCopiedHashKey((prev) => (prev === key ? null : prev));
    }, 1500);
  }, []);

  const handleTabKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>, currentIdx: number) => {
    let nextIdx = -1;
    if (e.key === 'ArrowRight') nextIdx = (currentIdx + 1) % PLATFORM_ORDER.length;
    else if (e.key === 'ArrowLeft') nextIdx = (currentIdx - 1 + PLATFORM_ORDER.length) % PLATFORM_ORDER.length;
    else if (e.key === 'Home') nextIdx = 0;
    else if (e.key === 'End') nextIdx = PLATFORM_ORDER.length - 1;
    if (nextIdx >= 0) {
      e.preventDefault();
      const nextKey = PLATFORM_ORDER[nextIdx];
      setActivePlatform(nextKey);
      tabRefs.current[nextKey]?.focus();
    }
  };

  const versionLabel = manifest?.version ? `v${manifest.version}` : '';
  const dateLabel = formatDateId(manifest?.updatedAt ?? null);
  const metaLine = [versionLabel, dateLabel].filter(Boolean).join(' · ');

  const activeMeta = PLATFORM_META[activePlatform];
  const activeArtifact = getPlatformArtifact(manifest, activePlatform);
  const activeFormat = activeArtifact?.format ? `.${activeArtifact.format}` : activeMeta.fallbackFormat;
  const activeArch = activeArtifact?.arch || activeMeta.fallbackArch;
  const activeSize = activeArtifact?.available ? formatBytes(activeArtifact.sizeBytes) : '';
  const activeHref = activeArtifact?.available
    ? buildDownloadHref(activeArtifact, manifest?.version || 'latest')
    : '';
  const shortHash = activeArtifact?.sha256 ? activeArtifact.sha256.slice(0, 12) : '';

  return (
    <main id="main" className="wrap fc-main page-enter">
      <div className="fc-stage">
        <header className="fc-head">
          <div className="fc-title-row">
            <img className="fc-brand-mark" src={lixlabsIcon} alt="" width={22} height={35} aria-hidden="true" />
            <h1 className="hero-title">Freecam Studio</h1>
          </div>
          <p className="fc-sub">
            Kendalikan kamera CDID dari browser HP di Windows, macOS, dan Linux.
          </p>
          {metaLine && <p className="fc-version tabular">{metaLine}</p>}
        </header>

        <section className="fc-download" aria-label="Unduhan desktop">
          <div className="fc-tabs" role="tablist" aria-label="Pilih sistem operasi">
            {PLATFORM_ORDER.map((key, idx) => {
              const selected = activePlatform === key;
              return (
                <button
                  key={key}
                  ref={(el) => {
                    tabRefs.current[key] = el;
                  }}
                  id={`fc-tab-${key}`}
                  className={`fc-tab${selected ? ' is-active' : ''}`}
                  type="button"
                  role="tab"
                  aria-selected={selected}
                  aria-controls={`fc-panel-${key}`}
                  tabIndex={selected ? 0 : -1}
                  onClick={() => setActivePlatform(key)}
                  onKeyDown={(e) => handleTabKeyDown(e, idx)}
                >
                  {PLATFORM_META[key].label}
                </button>
              );
            })}
          </div>

          <div
            id={`fc-panel-${activePlatform}`}
            className="fc-panel"
            role="tabpanel"
            aria-labelledby={`fc-tab-${activePlatform}`}
          >
            {loadState === 'loading' && (
              <p className="fc-state-line" role="status">
                Memuat daftar rilis...
              </p>
            )}

            {loadState === 'error' && (
              <div className="fc-err" role="alert">
                <span>Daftar rilis gagal dimuat. Periksa koneksi lalu coba lagi.</span>
                <button className="btn btn-quiet btn-sm" type="button" onClick={() => void loadManifest()}>
                  <RefreshCw className="ico-xs" strokeWidth={1.75} aria-hidden="true" />
                  <span>Coba lagi</span>
                </button>
              </div>
            )}

            {loadState === 'ready' && (
              <>
                <div className="fc-primary-row">
                  <div className="fc-primary-copy">
                    <h2 className="fc-os-title">{activeMeta.label}</h2>
                    <p className="fc-os-meta tabular">
                      {[activeFormat, activeArch, activeSize].filter(Boolean).join(' · ')}
                    </p>
                    {shortHash && activeArtifact?.sha256 && (
                      <button
                        className="fc-hash-btn tabular"
                        type="button"
                        onClick={() => void handleCopyHash(activePlatform, activeArtifact.sha256)}
                        aria-label={`Salin SHA-256 ${activeMeta.label}`}
                      >
                        {copiedHashKey === activePlatform ? (
                          <>
                            <Check className="ico-xs" strokeWidth={2} aria-hidden="true" />
                            <span>SHA-256 tersalin</span>
                          </>
                        ) : (
                          <>
                            <Copy className="ico-xs" strokeWidth={1.75} aria-hidden="true" />
                            <span>SHA-256: {shortHash}</span>
                          </>
                        )}
                      </button>
                    )}
                  </div>

                  <div className="fc-primary-action">
                    {activeArtifact?.available ? (
                      <a className="btn btn-primary fc-dl-btn" href={activeHref} download={activeArtifact.filename}>
                        <Download className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
                        <span>{activeMeta.cta}</span>
                      </a>
                    ) : (
                      <span className="fc-state-muted">
                        Paket untuk {activeMeta.label} belum tersedia pada rilis ini.
                      </span>
                    )}
                  </div>
                </div>

                <p className="fc-run-note">{activeMeta.runNote}</p>
              </>
            )}
          </div>
        </section>

        <section className="fc-compat" aria-label="Semua unduhan dan kompatibilitas">
          <div className="fc-compat-head">
            <h2 className="fc-compat-title">Semua platform</h2>
          </div>

          <ul className="fc-list">
            {PLATFORM_ORDER.map((key) => {
              const meta = PLATFORM_META[key];
              const art = getPlatformArtifact(manifest, key);
              const size = art?.available ? formatBytes(art.sizeBytes) : '';
              const detail = [
                art?.format ? `.${art.format}` : meta.fallbackFormat,
                art?.arch || meta.fallbackArch,
                size,
              ]
                .filter(Boolean)
                .join(' · ');

              return (
                <li key={key} className="fc-list-row">
                  <div className="fc-list-copy">
                    <span className="fc-list-name">{meta.label}</span>
                    <span className="fc-list-meta tabular">{detail}</span>
                  </div>
                  <div className="fc-list-action">
                    {art?.available ? (
                      <a
                        className="fc-list-link"
                        href={buildDownloadHref(art, manifest?.version || 'latest')}
                        download={art.filename}
                      >
                        Unduh
                      </a>
                    ) : (
                      <span className="fc-list-muted">
                        {loadState === 'loading' ? 'Memuat...' : 'Belum tersedia'}
                      </span>
                    )}
                  </div>
                </li>
              );
            })}
            <li className="fc-list-row">
              <div className="fc-list-copy">
                <span className="fc-list-name">Android &amp; iOS</span>
                <span className="fc-list-meta">
                  Chrome, Safari, iPadOS · Buka IP lokal atau scan QR tanpa install aplikasi
                </span>
              </div>
              <div className="fc-list-action">
                <span className="fc-list-muted">Controller Web</span>
              </div>
            </li>
          </ul>
        </section>
      </div>
    </main>
  );
}
