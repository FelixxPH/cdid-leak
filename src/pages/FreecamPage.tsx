import { Download, RefreshCw } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import lixlabsIcon from '../assets/lixlabs-icon.svg';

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
    format: string;
    arch: string;
  }
> = {
  windows: { label: 'Windows', format: '.exe', arch: 'x64' },
  macos: { label: 'macOS', format: '.zip', arch: 'Silicon & Intel' },
  linux: { label: 'Linux', format: '.tar.gz', arch: 'x64 & ARM64' },
};

const PLATFORM_ORDER: PlatformKey[] = ['windows', 'macos', 'linux'];
const VALID_PLATFORMS = new Set<PlatformKey>(['windows', 'macos', 'linux']);

function detectUserPlatform(): PlatformKey {
  if (typeof navigator === 'undefined') return 'windows';
  const ua = `${navigator.userAgent || ''} ${navigator.platform || ''}`.toLowerCase();
  if (ua.includes('mac') || ua.includes('darwin')) return 'macos';
  if (ua.includes('linux') && !ua.includes('android')) return 'linux';
  return 'windows';
}

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '';
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  const mb = bytes / (1024 * 1024);
  return `${mb.toFixed(mb < 10 ? 1 : 0)} MB`;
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

// Design Read: Industrial Matte + Cobalt Blue single-screen download strip (ENERGY 2 / RHYTHM 2 / MOTION 1).
export function FreecamPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [manifest, setManifest] = useState<ReleaseManifest | null>(null);
  const [loadState, setLoadState] = useState<LoadState>('loading');
  const [selectedPlatform, setSelectedPlatform] = useState<PlatformKey>(() => {
    const raw = (searchParams.get('os') ?? '').toLowerCase() as PlatformKey;
    return VALID_PLATFORMS.has(raw) ? raw : detectUserPlatform();
  });

  useEffect(() => {
    const next = new URLSearchParams(searchParams);
    next.set('os', selectedPlatform);
    if (next.toString() !== searchParams.toString()) {
      setSearchParams(next, { replace: true });
    }
  }, [selectedPlatform, searchParams, setSearchParams]);

  const selectPlatform = useCallback((key: PlatformKey) => {
    setSelectedPlatform(key);
  }, []);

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

  const versionLabel = manifest?.version ? `v${manifest.version}` : '';

  return (
    <main id="main" className="wrap fc-main page-enter">
      <div className="fc-stage">
        <header className="fc-head">
          <div className="fc-title-row">
            <img className="fc-brand-mark" src={lixlabsIcon} alt="" width={20} height={32} aria-hidden="true" />
            <h1 className="hero-title">Freecam Studio</h1>
            {versionLabel && <span className="fc-ver tabular">{versionLabel}</span>}
          </div>
          <p className="fc-sub">Kontrol kamera CDID dari browser HP.</p>
        </header>

        {loadState === 'error' ? (
          <div className="fc-err" role="alert">
            <span>Gagal memuat rilis.</span>
            <button className="btn btn-quiet btn-sm" type="button" onClick={() => void loadManifest()}>
              <RefreshCw className="ico-xs" strokeWidth={1.75} aria-hidden="true" />
              <span>Coba lagi</span>
            </button>
          </div>
        ) : (
          <section className="fc-platforms" aria-label="Unduhan desktop">
            {PLATFORM_ORDER.map((key) => {
              const meta = PLATFORM_META[key];
              const art = getPlatformArtifact(manifest, key);
              const size = art?.available ? formatBytes(art.sizeBytes) : '';
              const detail = [art?.format ? `.${art.format}` : meta.format, meta.arch, size]
                .filter(Boolean)
                .join(' · ');
              const isSelected = key === selectedPlatform;

              return (
                <div
                  key={key}
                  className="fc-plat"
                  onClick={() => selectPlatform(key)}
                >
                  <div className="fc-plat-copy">
                    <h2 className="fc-plat-name">{meta.label}</h2>
                    <span className="fc-plat-meta tabular">
                      {loadState === 'loading' ? 'Memuat...' : detail}
                    </span>
                  </div>
                  <div className="fc-plat-action">
                    {loadState === 'ready' && art?.available ? (
                      <a
                        className={`btn ${isSelected ? 'btn-primary' : 'btn-quiet'} fc-dl-btn`}
                        href={buildDownloadHref(art, manifest?.version || 'latest')}
                        download={art.filename}
                        onClick={() => selectPlatform(key)}
                      >
                        <Download className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
                        <span>Unduh</span>
                      </a>
                    ) : (
                      <span className="fc-plat-muted">
                        {loadState === 'loading' ? '...' : 'Belum tersedia'}
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </section>
        )}

        <p className="fc-foot-meta">
          HP: Android &amp; iOS (Browser) · Scan QR · Maks 1 sesi
        </p>
      </div>
    </main>
  );
}
