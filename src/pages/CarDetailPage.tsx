import { AnimatePresence, m } from 'framer-motion';
import {
  Check,
  ChevronLeft,
  Copy,
  Download,
  Image as ImageIcon,
  Share2,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  getCachedCatalog,
  loadCarDetail,
  loadCatalog,
  prefetchCarDetail,
} from '../lib/catalog';
import {
  LABELS,
  MAIN_KEYS,
  RESERVED_PROPS,
  TECH_KEYS,
  copyText,
  formatNumber,
  formatRupiah,
  formatSpecValue,
  formatWibDateTime,
  isNewCar,
  parseRobloxColor,
  toNumeric,
} from '../lib/format';
import type { CarDetail, CarSummary, CatalogData } from '../types';

const EASE = [0.16, 1, 0.3, 1] as const;

type SpecTab = 'main' | 'tech';

function SpecRows({
  keys,
  props,
}: {
  keys: string[];
  props: Record<string, unknown>;
}) {
  const [copiedHex, setCopiedHex] = useState<string | null>(null);

  const handleCopyColor = async (hex: string) => {
    const ok = await copyText(hex);
    if (!ok) return;
    setCopiedHex(hex);
    window.setTimeout(() => setCopiedHex((curr) => (curr === hex ? null : curr)), 1400);
  };

  return (
    <dl className="spec-dl">
      {keys.map((key) => {
        if (!(key in props)) return null;
        if (key === 'TBoost' && (toNumeric(props.TurboCharger) ?? 0) <= 0) return null;
        if (key === 'SBoost' && (toNumeric(props.SuperCharger) ?? 0) <= 0) return null;

        const value = props[key];
        const label = LABELS[key] ?? key;
        const color = parseRobloxColor(value);

        if (color) {
          const isCopied = copiedHex === color.hex;
          return (
            <div key={key} className="spec-row span-2">
              <dt className="spec-dt">{label}</dt>
              <dd className="spec-dd is-color">
                <button
                  className={isCopied ? 'color-btn is-copied' : 'color-btn'}
                  type="button"
                  onClick={() => handleCopyColor(color.hex)}
                  aria-label={`Salin kode warna ${color.hex}`}
                >
                  <svg className="swatch" viewBox="0 0 16 16" aria-hidden="true">
                    <rect width="16" height="16" rx="3" fill={color.hex} />
                  </svg>
                  <span className="color-text">
                    {isCopied ? `Tersalin ${color.hex}` : color.label}
                  </span>
                </button>
              </dd>
            </div>
          );
        }

        const formatted = formatSpecValue(key, value);
        const spanClass = key === 'Engine' ? 'spec-row span-2' : 'spec-row';
        const ddClass = key === 'Engine' ? 'spec-dd is-wrap' : 'spec-dd';

        return (
          <div key={key} className={spanClass}>
            <dt className="spec-dt">{label}</dt>
            <dd className={ddClass} title={formatted}>
              {formatted}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}

export function CarDetailPage() {
  const { slug = '' } = useParams();
  const [catalog, setCatalog] = useState<CatalogData | null>(() => getCachedCatalog());
  const [detail, setDetail] = useState<CarDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<SpecTab>('main');
  const [copiedState, setCopiedState] = useState<'share' | 'json' | string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    setActiveTab('main');

    Promise.all([catalog ? Promise.resolve(catalog) : loadCatalog(), loadCarDetail(slug)])
      .then(([cat, det]) => {
        if (!active) return;
        setCatalog(cat);
        setDetail(det);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Gagal memuat detail mobil.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [slug, catalog]);

  const car: CarSummary | null = useMemo(
    () => (catalog ? (catalog.slugMap.get(slug) ?? null) : null),
    [catalog, slug],
  );

  useEffect(() => {
    if (car) document.title = `${car.name} | CDID Leak - LixLabs`;
    else if (!loading && !error) document.title = 'Mobil tidak ditemukan | CDID Leak';
  }, [car, loading, error]);

  const relatedCars = useMemo(() => {
    if (!catalog || !car || car.dealer === '-') return [];
    const group = catalog.dealerGroups.get(car.dealer) ?? [];
    return group.filter((item) => item.slug !== car.slug).slice(0, 4);
  }, [catalog, car]);

  const { mainKeys, techKeys } = useMemo(() => {
    if (!detail) return { mainKeys: [] as string[], techKeys: [] as string[] };
    const props = detail.props;
    const used = new Set<string>(RESERVED_PROPS);
    const main = MAIN_KEYS.filter((k) => {
      used.add(k);
      return k in props;
    });
    const extra = Object.keys(props)
      .filter((k) => !used.has(k) && !(TECH_KEYS as readonly string[]).includes(k))
      .sort();
    const tech = [...TECH_KEYS, ...extra].filter((k) => k in props);
    return { mainKeys: main, techKeys: tech };
  }, [detail]);

  const flashCopy = (id: string) => {
    setCopiedState(id);
    window.setTimeout(() => setCopiedState((curr) => (curr === id ? null : curr)), 1400);
  };

  if (error) {
    return (
      <main id="main" className="wrap nf-main">
        <h1 className="nf-title">Gagal memuat detail mobil</h1>
        <p className="nf-desc">
          Data kendaraan tidak dapat diambil ({error}). Kembali ke katalog atau coba muat ulang halaman.
        </p>
        <div className="car-actions">
          <Link className="btn btn-primary" to="/">
            Kembali ke katalog
          </Link>
          <button
            className="btn btn-quiet"
            type="button"
            onClick={() => window.location.reload()}
          >
            Muat ulang
          </button>
        </div>
      </main>
    );
  }

  if (loading) {
    return (
      <main id="main" className="wrap car-main" aria-busy="true">
        <p className="sr-only">Memuat spesifikasi mobil...</p>
        <section className="car-top">
          <div className="car-top-left">
            <div className="skeleton-line short" />
          </div>
        </section>
        <div className="car-layout">
          <div className="skeleton-card">
            <div className="skeleton-media" />
          </div>
          <div className="skeleton-body">
            <div className="skeleton-line" />
            <div className="skeleton-line" />
            <div className="skeleton-line short" />
          </div>
        </div>
      </main>
    );
  }

  if (!car || !detail) {
    return (
      <main id="main" className="wrap nf-main">
        <h1 className="nf-title">Mobil tidak ditemukan</h1>
        <p className="nf-desc">
          Halaman yang kamu buka tidak ada di database CarData saat ini atau sudah berubah nama.
        </p>
        <Link className="btn btn-primary" to="/">
          Kembali ke katalog
        </Link>
      </main>
    );
  }

  const isNew = isNewCar(car.added);
  const mediaItems: { label: string; id: string; filename: string; priority?: boolean }[] = [];
  if (car.imgId) {
    mediaItems.push({
      label: 'Thumbnail',
      id: car.imgId,
      filename: `${car.slug}_car_${car.imgId}.webp`,
      priority: true,
    });
  }
  if (detail.rimId) {
    mediaItems.push({
      label: 'Velg',
      id: detail.rimId,
      filename: `${car.slug}_rim_${detail.rimId}.webp`,
    });
  }

  const handleShare = async () => {
    const ok = await copyText(window.location.href);
    if (ok) flashCopy('share');
  };

  const handleCopyJson = async () => {
    const ok = await copyText(JSON.stringify(detail.props, null, 2));
    if (ok) flashCopy('json');
  };

  const handleCopyAssetId = async (id: string) => {
    const ok = await copyText(id);
    if (ok) flashCopy(`asset-${id}`);
  };

  return (
    <m.main
      id="main"
      className="wrap car-main"
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -6 }}
      transition={{ duration: 0.24, ease: EASE }}
    >
      <section className="car-top">
        <div className="car-top-left">
          <Link className="crumb" to="/">
            <ChevronLeft className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
            <span>Semua mobil</span>
          </Link>
          <div className="car-title-row">
            <h1 className="car-h1">{car.name}</h1>
            {isNew && <span className="badge-new badge-inline">NEW</span>}
          </div>
          <p className="car-id">
            {car.key} · update {formatWibDateTime(catalog?.meta.updatedMs ?? 0, false)}
          </p>
        </div>

        <div className="car-top-right">
          <span className="car-price">{formatRupiah(car.cost)}</span>
          <div className="car-actions">
            <button
              className={copiedState === 'share' ? 'btn btn-done btn-sm' : 'btn btn-primary btn-sm'}
              type="button"
              onClick={handleShare}
            >
              {copiedState === 'share' ? (
                <Check className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
              ) : (
                <Share2 className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
              )}
              <span>{copiedState === 'share' ? 'Tersalin' : 'Bagikan'}</span>
            </button>
            <button
              className={copiedState === 'json' ? 'btn btn-done btn-sm' : 'btn btn-quiet btn-sm'}
              type="button"
              onClick={handleCopyJson}
            >
              {copiedState === 'json' ? (
                <Check className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
              ) : (
                <Copy className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
              )}
              <span>{copiedState === 'json' ? 'Tersalin' : 'Salin JSON'}</span>
            </button>
          </div>
        </div>
      </section>

      <section className={mediaItems.length > 0 ? 'car-layout' : 'car-layout no-media'}>
        <div className="car-left-col">
          {mediaItems.length > 0 && (
            <div className={mediaItems.length === 1 ? 'media-stack is-single' : 'media-stack'}>
              {mediaItems.map((item) => {
                const assetKey = `asset-${item.id}`;
                const assetCopied = copiedState === assetKey;
                return (
                  <figure key={item.id} className="media-box">
                    <div className="media-frame">
                      <img
                        src={`/assets/${item.id}.webp`}
                        alt={`${item.label} ${car.name}`}
                        width={420}
                        height={420}
                        loading={item.priority ? 'eager' : 'lazy'}
                        decoding="async"
                      />
                    </div>
                    <figcaption className="media-foot">
                      <div className="media-meta">
                        <span className="media-lbl">{item.label}</span>
                        <button
                          className="media-id-btn media-id"
                          type="button"
                          onClick={() => handleCopyAssetId(item.id)}
                          aria-label={`Salin ID aset ${item.id}`}
                        >
                          <span>{assetCopied ? 'ID tersalin' : `#${item.id}`}</span>
                        </button>
                      </div>
                      <a
                        className="btn btn-quiet btn-sm"
                        href={`/assets/${item.id}.webp`}
                        download={item.filename}
                      >
                        <Download className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
                        <span>Unduh</span>
                      </a>
                    </figcaption>
                  </figure>
                );
              })}
            </div>
          )}

          <div className="stats-strip" aria-label="Ringkasan performa">
            <div>
              <div className="stat-label">Dealership</div>
              <div className="stat-val" title={car.dealer}>
                {car.dealer}
              </div>
            </div>
            <div>
              <div className="stat-label">Horsepower</div>
              <div className="stat-val">{formatNumber(car.hp, '', ' HP')}</div>
            </div>
            <div>
              <div className="stat-label">Top Speed</div>
              <div className="stat-val">{formatNumber(car.speed, '', ' km/h')}</div>
            </div>
            <div>
              <div className="stat-label">Status</div>
              <div className="stat-val">{car.unob ? 'Unobtainable' : 'Obtainable'}</div>
            </div>
          </div>
        </div>

        <div>
          <div className="spec-tabs" role="tablist" aria-label="Kategori spesifikasi">
            <button
              className="spec-tab"
              type="button"
              role="tab"
              aria-selected={activeTab === 'main'}
              aria-controls="spec-pane-main"
              onClick={() => setActiveTab('main')}
            >
              Spesifikasi
              {activeTab === 'main' && (
                <m.span
                  layoutId="spec-tab-indicator"
                  className="spec-tab-line"
                  transition={{ duration: 0.22, ease: EASE }}
                />
              )}
            </button>
            {techKeys.length > 0 && (
              <button
                className="spec-tab"
                type="button"
                role="tab"
                aria-selected={activeTab === 'tech'}
                aria-controls="spec-pane-tech"
                onClick={() => setActiveTab('tech')}
              >
                Teknis &amp; Suspensi ({techKeys.length})
                {activeTab === 'tech' && (
                  <m.span
                    layoutId="spec-tab-indicator"
                    className="spec-tab-line"
                    transition={{ duration: 0.22, ease: EASE }}
                  />
                )}
              </button>
            )}
          </div>

          <AnimatePresence mode="wait">
            {activeTab === 'main' ? (
              <m.div
                key="main"
                id="spec-pane-main"
                role="tabpanel"
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.18, ease: EASE }}
              >
                <SpecRows keys={mainKeys} props={detail.props} />
              </m.div>
            ) : (
              <m.div
                key="tech"
                id="spec-pane-tech"
                role="tabpanel"
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.18, ease: EASE }}
              >
                <SpecRows keys={techKeys} props={detail.props} />
              </m.div>
            )}
          </AnimatePresence>
        </div>
      </section>

      {relatedCars.length > 0 && (
        <section className="rel-strip" aria-label={`Mobil lain di ${car.dealer}`}>
          <div className="rel-bar">
            <span>
              Lainnya di <strong>{car.dealer}</strong>
            </span>
            <Link className="flx-link" to="/">
              Lihat semua
            </Link>
          </div>
          <ul className="rel-row">
            {relatedCars.map((item) => (
              <li key={item.slug}>
                <Link
                  className="rel-item"
                  to={`/car/${item.slug}/`}
                  onMouseEnter={() => prefetchCarDetail(item.slug)}
                  onFocus={() => prefetchCarDetail(item.slug)}
                >
                  <div className="rel-thumb">
                    {item.imgId ? (
                      <img
                        src={`/assets/${item.imgId}.webp`}
                        alt={item.name}
                        width={48}
                        height={34}
                        loading="lazy"
                        decoding="async"
                      />
                    ) : (
                      <ImageIcon size={16} strokeWidth={1.5} aria-hidden="true" />
                    )}
                  </div>
                  <div className="rel-info">
                    <span className="rel-name" title={item.name}>
                      {item.name}
                    </span>
                    <span className="rel-cost">{formatRupiah(item.cost)}</span>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </m.main>
  );
}
