import { AnimatePresence, m } from 'framer-motion';
import {
  Check,
  ChevronLeft,
  Copy,
  Download,
  Gift,
  GitCompare,
  Image as ImageIcon,
  Share2,
  Wrench,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  getCachedCatalog,
  getCachedGameData,
  loadCarDetail,
  loadCatalog,
  loadGameData,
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
  isUpdatedCar,
  parseRobloxColor,
  toNumeric,
} from '../lib/format';
import type { CarDetail, CarSummary, CatalogData, GameData } from '../types';

const PASS_LABELS: Record<string, string> = {
  LimitedCar: 'Limited',
  ExclusiveCar: 'Exclusive',
  LuxuryCar: 'Luxury Pass',
  RareImportCar: 'Rare Imports',
  RetroCar: 'Retro Pass',
  EmergencyCar: 'Emergency',
  NewCar: 'New',
};

const TUNING_LABELS: Record<string, string> = {
  ecu: 'ECU Remap',
  internals: 'Engine Internals',
  turbo: 'Turbo',
  supercharger: 'Supercharger',
  twincharger: 'TwinCharger',
};

const BOX_LABELS: Record<string, string> = {
  MinigameBox: 'Minigame Box',
  RaidBox: 'Raid Box',
  LimitedBox: 'Limited Box',
  RobuxBox: 'Robux Box',
  GamepassBox: 'Gamepass Box',
  LegendaryBox: 'Legendary Box',
  EpicBox: 'Epic Box',
  RareBox: 'Rare Box',
  CommonBox: 'Common Box',
};

function formatDropPct(frac: number): string {
  const pct = frac * 100;
  if (pct < 0.01) return `${pct.toFixed(4)}%`;
  if (pct < 0.1) return `${pct.toFixed(3)}%`;
  if (pct < 1) return `${pct.toFixed(2)}%`;
  return `${pct % 1 === 0 ? pct.toFixed(0) : pct.toFixed(2)}%`;
}

const EASE = [0.16, 1, 0.3, 1] as const;

type SpecTab = 'main' | 'tech' | 'calc';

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
  const [gameData, setGameData] = useState<GameData | null>(() => getCachedGameData());
  const [detail, setDetail] = useState<CarDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<SpecTab>('main');
  const [copiedState, setCopiedState] = useState<'share' | 'json' | string | null>(null);
  const [calcInternals, setCalcInternals] = useState(0);
  const [calcBrake, setCalcBrake] = useState(0);
  const [calcEcu, setCalcEcu] = useState(0);
  const [calcLimiter, setCalcLimiter] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    setActiveTab('main');
    setCalcInternals(0);
    setCalcBrake(0);
    setCalcEcu(0);
    setCalcLimiter(false);

    Promise.all([
      catalog ? Promise.resolve(catalog) : loadCatalog(),
      gameData ? Promise.resolve(gameData) : loadGameData(),
      loadCarDetail(slug),
    ])
      .then(([cat, gd, det]) => {
        if (!active) return;
        setCatalog(cat);
        setGameData(gd);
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
  }, [slug, catalog, gameData]);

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
  const isUpdated = isUpdatedCar(car.updated);
  const recentChanges = isUpdated && detail.changes ? detail.changes : [];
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
            {isUpdated && <span className="badge-updated badge-inline">UPDATED</span>}
          </div>
          <p className="car-id">
            {car.key} · update {formatWibDateTime(catalog?.meta.updatedMs ?? 0, false)}
          </p>
        </div>

        <div className="car-top-right">
          <span className="car-price">{formatRupiah(car.cost)}</span>
          <div className="car-actions">
            <Link className="btn btn-quiet btn-sm" to={`/compare?cars=${car.slug}`}>
              <GitCompare className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
              <span>Bandingkan</span>
            </Link>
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
            {car.cost !== null && (
              <div>
                <div className="stat-label">
                  Harga Jual ({Math.round((gameData?.vehiclePrices.SellRate ?? 0.8) * 100)}%)
                </div>
                <div className="stat-val">
                  {formatRupiah(Math.round(car.cost * (gameData?.vehiclePrices.SellRate ?? 0.8)))}
                </div>
              </div>
            )}
            {detail.extra?.odometer && (
              <div>
                <div className="stat-label">Odometer Dealer</div>
                <div className="stat-val">
                  {formatNumber(detail.extra.odometer[0])}–{formatNumber(detail.extra.odometer[1])} km
                </div>
              </div>
            )}
          </div>

          {detail.extra && (
            <div className="extra-meta-box">
              {detail.extra.passes && detail.extra.passes.length > 0 && (
                <div className="extra-group">
                  <span className="extra-label">Akses / Kategori</span>
                  <div className="chip-row">
                    {detail.extra.passes.map((p) => (
                      <span key={p} className="meta-chip">
                        {PASS_LABELS[p] ?? p}
                      </span>
                    ))}
                    {detail.extra.limitedStock === 'new' && (
                      <span className="meta-chip is-warn">New Limited Stock</span>
                    )}
                    {detail.extra.limitedStock === 'archive' && (
                      <span className="meta-chip">Limited Stock</span>
                    )}
                  </div>
                </div>
              )}

              {(detail.extra.noMod || (detail.extra.tuning && detail.extra.tuning.length > 0)) && (
                <div className="extra-group">
                  <span className="extra-label">Kompatibilitas Tuning</span>
                  <div className="chip-row">
                    {detail.extra.noMod ? (
                      <span className="meta-chip is-warn">Tidak bisa dimodif</span>
                    ) : (
                      detail.extra.tuning?.map((t) => (
                        <span key={t} className="meta-chip is-accent">
                          {TUNING_LABELS[t] ?? t}
                        </span>
                      ))
                    )}
                  </div>
                </div>
              )}

              {detail.extra.fuels && detail.extra.fuels.length > 0 && (
                <div className="extra-group">
                  <span className="extra-label">BBM yang Cocok</span>
                  <div className="chip-row">
                    {detail.extra.fuels.map((f) => {
                      const fp = gameData?.fuelPrices[f];
                      return (
                        <span key={f} className="meta-chip">
                          {f}
                          {fp ? ` (${formatRupiah(fp)})` : ''}
                        </span>
                      );
                    })}
                  </div>
                </div>
              )}

              {detail.extra.boxes && detail.extra.boxes.length > 0 && (
                <div className="extra-group">
                  <span className="extra-label">
                    <Gift className="ico-xs" aria-hidden="true" /> Bisa didapat dari Box
                  </span>
                  <div className="chip-row">
                    {detail.extra.boxes.map((b) => (
                      <Link
                        key={`${b.box}-${b.tier}`}
                        to={`/boxes?box=${b.box}`}
                        className="meta-chip is-link"
                      >
                        {BOX_LABELS[b.box] ?? b.box} · {b.tier} ({formatDropPct(b.itemChance)})
                      </Link>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        <div>
          {recentChanges.length > 0 && (
            <section className="changes-box" aria-label="Perubahan terbaru">
              <div className="changes-head">
                <span>Perubahan terbaru ({recentChanges.length})</span>
                <span className="changes-time tabular">
                  {formatWibDateTime((detail.updatedAt ?? car.updated) * 1000, false)}
                </span>
              </div>
              <div className="changes-list">
                {recentChanges.map((change) => (
                  <div key={change.field} className="change-row">
                    <span className="change-field">{LABELS[change.field] ?? change.field}</span>
                    <span className="change-vals">
                      <span className="change-old">{formatSpecValue(change.field, change.old)}</span>
                      <span className="change-arrow" aria-hidden="true">→</span>
                      <span className="change-new">{formatSpecValue(change.field, change.new)}</span>
                    </span>
                  </div>
                ))}
              </div>
            </section>
          )}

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
            {gameData && (
              <button
                className="spec-tab"
                type="button"
                role="tab"
                aria-selected={activeTab === 'calc'}
                aria-controls="spec-pane-calc"
                onClick={() => setActiveTab('calc')}
              >
                <Wrench className="ico-xs" style={{ marginRight: 5 }} aria-hidden="true" />
                Upgrade &amp; Farming
                {activeTab === 'calc' && (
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
            ) : activeTab === 'tech' ? (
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
            ) : (
              gameData && (
                <m.section
                  key="calc"
                  id="spec-pane-calc"
                  role="tabpanel"
                  className="calc-panel"
                  style={{ marginTop: 14 }}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -4 }}
                  transition={{ duration: 0.18, ease: EASE }}
                  aria-label="Kalkulator upgrade dan farming"
                >
                  {(() => {
                    const vp = gameData.vehiclePrices;
                    const canInternals = Boolean(detail.extra?.tuning?.includes('internals'));
                    const canEcu = Boolean(detail.extra?.tuning?.includes('ecu'));
                    const noMod = Boolean(detail.extra?.noMod);

                    const intPrices = [
                      0,
                      vp.EngineInternalsStage1Price ?? 45000000,
                      vp.EngineInternalsStage2Price ?? 55000000,
                      vp.EngineInternalsStage3Price ?? 70000000,
                    ];
                    const intMults = [
                      1,
                      vp.HorsepowerLevel1 ?? 1.1,
                      vp.HorsepowerLevel2 ?? 1.3,
                      vp.HorsepowerLevel3 ?? 1.5,
                    ];
                    const bfPrices = [
                      0,
                      vp.BFLevel1Price ?? 10000000,
                      vp.BFLevel2Price ?? 25000000,
                      vp.BFLevel3Price ?? 40000000,
                    ];
                    const bfAdd = [
                      0,
                      vp.BrakeforceLevel1 ?? 300,
                      vp.BrakeforceLevel2 ?? 750,
                      vp.BrakeforceLevel3 ?? 1500,
                    ];
                    const ecuPrices = [
                      0,
                      vp.ECURemapStage1Price ?? 2000000,
                      vp.ECURemapStage2Price ?? 4500000,
                      vp.ECURemapStage3Price ?? 6000000,
                    ];
                    const limiterPrice = vp.DeleteLimiter ?? 100000000;

                    const modCost =
                      (canInternals ? intPrices[calcInternals] : 0) +
                      bfPrices[calcBrake] +
                      (canEcu ? ecuPrices[calcEcu] : 0) +
                      (calcLimiter ? limiterPrice : 0);
                    const totalCost = (car.cost ?? 0) + modCost;
                    const projHp =
                      car.hp !== null
                        ? Math.round(car.hp * (canInternals ? intMults[calcInternals] : 1))
                        : null;
                    const projBrake = car.brake !== null ? car.brake + bfAdd[calcBrake] : null;

                    const jobSalary = gameData.jobs.list[0]?.salary ?? 14000000;
                    const jobSalaryPass = Math.round(
                      jobSalary * (1 + (gameData.jobs.gamepassBonus || 0.5)),
                    );
                    const mgWinCash =
                      gameData.minigame.Reward?.PublicServer?.WIN_CASH_REWARD ?? 100000000;

                    const shifts = totalCost > 0 ? Math.ceil(totalCost / jobSalary) : 0;
                    const shiftsPass = totalCost > 0 ? Math.ceil(totalCost / jobSalaryPass) : 0;
                    const mgWins = totalCost > 0 ? Math.ceil(totalCost / mgWinCash) : 0;

                    return (
                      <>
                        {!noMod && (
                          <div className="calc-controls">
                            <div className="calc-row">
                              <span className="extra-label">
                                Engine Internals {!canInternals ? '(tidak didukung)' : ''}
                              </span>
                              <div className="seg-group">
                                {['Stock', 'Lv 1', 'Lv 2', 'Lv 3'].map((lbl, idx) => (
                                  <button
                                    key={lbl}
                                    type="button"
                                    disabled={!canInternals}
                                    className={
                                      calcInternals === idx ? 'seg-btn is-active' : 'seg-btn'
                                    }
                                    onClick={() => setCalcInternals(idx)}
                                  >
                                    {lbl}
                                  </button>
                                ))}
                              </div>
                            </div>

                            <div className="calc-row">
                              <span className="extra-label">Brake Force</span>
                              <div className="seg-group">
                                {['Stock', 'Lv 1', 'Lv 2', 'Lv 3'].map((lbl, idx) => (
                                  <button
                                    key={lbl}
                                    type="button"
                                    className={calcBrake === idx ? 'seg-btn is-active' : 'seg-btn'}
                                    onClick={() => setCalcBrake(idx)}
                                  >
                                    {lbl}
                                  </button>
                                ))}
                              </div>
                            </div>

                            {canEcu && (
                              <div className="calc-row">
                                <span className="extra-label">ECU Remap</span>
                                <div className="seg-group">
                                  {['Stock', 'Lv 1', 'Lv 2', 'Lv 3'].map((lbl, idx) => (
                                    <button
                                      key={lbl}
                                      type="button"
                                      className={calcEcu === idx ? 'seg-btn is-active' : 'seg-btn'}
                                      onClick={() => setCalcEcu(idx)}
                                    >
                                      {lbl}
                                    </button>
                                  ))}
                                </div>
                              </div>
                            )}

                            <div className="calc-row">
                              <label className="toggle-chip">
                                <input
                                  type="checkbox"
                                  checked={calcLimiter}
                                  onChange={(e) => setCalcLimiter(e.target.checked)}
                                />
                                <span>Delete Limiter ({formatRupiah(limiterPrice)})</span>
                              </label>
                            </div>
                          </div>
                        )}

                        <div className="calc-summary">
                          <div className="mini-stat">
                            <span className="mini-stat-label">Proyeksi HP</span>
                            <strong className="mini-stat-val">
                              {projHp !== null ? formatNumber(projHp, '', ' HP') : '-'}
                            </strong>
                          </div>
                          <div className="mini-stat">
                            <span className="mini-stat-label">Proyeksi Brake</span>
                            <strong className="mini-stat-val">
                              {projBrake !== null ? formatNumber(projBrake) : '-'}
                            </strong>
                          </div>
                          <div className="mini-stat">
                            <span className="mini-stat-label">Total (Mobil + Mod)</span>
                            <strong className="mini-stat-val">{formatRupiah(totalCost)}</strong>
                          </div>
                          <div className="mini-stat">
                            <span className="mini-stat-label">Estimasi Kerja</span>
                            <strong className="mini-stat-val">
                              {shifts} shift ({shiftsPass} w/ pass) · {mgWins}× menang minigame
                            </strong>
                          </div>
                        </div>
                      </>
                    );
                  })()}
                </m.section>
              )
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
