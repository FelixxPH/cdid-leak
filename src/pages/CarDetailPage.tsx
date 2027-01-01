import {
  Check,
  ChevronLeft,
  Copy,
  Download,
  Gift,
  GitCompare,
  Image as ImageIcon,
  Info,
  Share2,
  Wrench,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import {
  getCachedCatalog,
  getCachedGameData,
  loadCarDetail,
  loadCatalog,
  loadGameData,
  prefetchCarDetail,
} from '../lib/catalog';
import {
  BODYKIT_LABELS,
  CLASS_LABELS,
  LABELS,
  MAIN_KEYS,
  PASS_LABELS,
  PLATE_LABELS,
  RESERVED_PROPS,
  TECH_KEYS,
  copyText,
  formatNumber,
  formatRupiah,
  formatSpecValue,
  formatWibDateTime,
  getPassBadgeClass,
  getPassLabel,
  isNewCar,
  isUpdatedCar,
  parseRobloxColor,
  toNumeric,
} from '../lib/format';
import { getCarUpdateNote } from '../lib/updateInfo';
import type { CarDetail, CarSummary, CatalogData, GameData } from '../types';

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

type SpecTab = 'main' | 'tech' | 'calc';

function clampStage(raw: string | null): number {
  const n = Number.parseInt(raw ?? '0', 10);
  if (!Number.isFinite(n)) return 0;
  return Math.max(0, Math.min(3, n));
}

function readDetailParams(params: URLSearchParams): {
  activeTab: SpecTab;
  calcInternals: number;
  calcBrake: number;
  calcEcu: number;
  calcLimiter: boolean;
} {
  const tabRaw = params.get('tab');
  const activeTab: SpecTab = tabRaw === 'tech' || tabRaw === 'calc' ? tabRaw : 'main';
  return {
    activeTab,
    calcInternals: clampStage(params.get('int')),
    calcBrake: clampStage(params.get('brk')),
    calcEcu: clampStage(params.get('ecu')),
    calcLimiter: params.get('lim') === '1',
  };
}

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
  const [searchParams, setSearchParams] = useSearchParams();
  const initialDetail = useMemo(() => readDetailParams(searchParams), []);
  const [catalog, setCatalog] = useState<CatalogData | null>(() => getCachedCatalog());
  const [gameData, setGameData] = useState<GameData | null>(() => getCachedGameData());
  const [detail, setDetail] = useState<CarDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [activeTab, setActiveTab] = useState<SpecTab>(initialDetail.activeTab);
  const [copiedState, setCopiedState] = useState<'share' | 'json' | string | null>(null);
  const [calcInternals, setCalcInternals] = useState(initialDetail.calcInternals);
  const [calcBrake, setCalcBrake] = useState(initialDetail.calcBrake);
  const [calcEcu, setCalcEcu] = useState(initialDetail.calcEcu);
  const [calcLimiter, setCalcLimiter] = useState(initialDetail.calcLimiter);

  useEffect(() => {
    const next = new URLSearchParams();
    if (activeTab !== 'main') next.set('tab', activeTab);
    if (calcInternals > 0) next.set('int', String(calcInternals));
    if (calcBrake > 0) next.set('brk', String(calcBrake));
    if (calcEcu > 0) next.set('ecu', String(calcEcu));
    if (calcLimiter) next.set('lim', '1');
    if (next.toString() !== searchParams.toString()) {
      setSearchParams(next, { replace: true });
    }
  }, [activeTab, calcInternals, calcBrake, calcEcu, calcLimiter, searchParams, setSearchParams]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(false);

    if (!getCachedGameData()) {
      loadGameData().then((gd) => {
        if (active && gd) setGameData(gd);
      });
    }

    const catPromise = getCachedCatalog() ? Promise.resolve(getCachedCatalog()!) : loadCatalog();
    Promise.all([catPromise, loadCarDetail(slug)])
      .then(([cat, det]) => {
        if (!active) return;
        setCatalog(cat);
        setDetail(det);
      })
      .catch(() => {
        if (active) setError(true);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [slug]);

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
      <main id="main" className="wrap nf-main page-enter">
        <h1 className="nf-title">Gagal memuat data mobil</h1>
        <p className="nf-desc">Coba muat ulang atau kembali ke daftar mobil.</p>
        <div className="car-actions">
          <Link className="btn btn-primary" to="/">
            Kembali ke mobil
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
        <p className="sr-only">Memuat spesifikasi...</p>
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
      <main id="main" className="wrap nf-main page-enter">
        <h1 className="nf-title">Mobil tidak ditemukan</h1>
        <p className="nf-desc">Data mobil tidak tersedia saat ini.</p>
        <Link className="btn btn-primary" to="/">
          Kembali ke mobil
        </Link>
      </main>
    );
  }

  const carPasses = detail.extra?.passes?.length ? detail.extra.passes : car.passes;
  const isNew = isNewCar(car.added);
  const isUpdated = isUpdatedCar(car.updated);
  const accessBadges = carPasses;
  const accessSummary =
    carPasses.length > 0 ? carPasses.map(getPassLabel).join(', ') : 'Standar';
  const carUpdateNote = getCarUpdateNote({
    isNew,
    isUpdated,
    addedSec: car.added,
    updatedSec: car.updated,
  });
  const recentChanges =
    isUpdated && detail.changes
      ? detail.changes.filter(
          (c) => formatSpecValue(c.field, c.old) !== formatSpecValue(c.field, c.new),
        )
      : [];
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
    <main id="main" className="wrap car-main page-enter">
      <section className="car-top">
        <div className="car-top-left">
          <Link className="crumb" to="/">
            <ChevronLeft className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
            <span>Mobil</span>
          </Link>
          <div className="car-title-row">
            <h1 className="car-h1">{car.name}</h1>
            {isNew && <span className="badge-new badge-inline" title="Baru masuk web">NEW</span>}
            {isUpdated && <span className="badge-updated badge-inline" title="Baru diperbarui di web">UPDATED</span>}
            {accessBadges.map((passKey) => (
              <span key={passKey} className={`${getPassBadgeClass(passKey)} badge-inline`}>
                {getPassLabel(passKey).toUpperCase()}
              </span>
            ))}
          </div>
          <p className="car-id">
            {car.dealer} · update {formatWibDateTime(catalog?.meta.updatedMs ?? 0, false)}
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
              <span>{copiedState === 'json' ? 'Tersalin' : 'JSON'}</span>
            </button>
          </div>
        </div>
      </section>

      {carUpdateNote && (
        <div className="update-notice is-compact" role="note">
          <Info className="update-notice-ico" strokeWidth={1.75} aria-hidden="true" />
          <p className="update-notice-desc">{carUpdateNote}</p>
        </div>
      )}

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
                          <span>{assetCopied ? 'Tersalin' : `#${item.id}`}</span>
                        </button>
                      </div>
                      <div className="chip-row">
                        {item.id === detail.rimId && (
                          <Link
                            className="btn btn-quiet btn-sm"
                            to={`/rims?id=${item.id}`}
                          >
                            Galeri Velg
                          </Link>
                        )}
                        <a
                          className="btn btn-quiet btn-sm"
                          href={`/assets/${item.id}.webp`}
                          download={item.filename}
                        >
                          <Download className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
                          <span>Unduh</span>
                        </a>
                      </div>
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
              <div className="stat-label">Akses</div>
              <div className="stat-val" title={accessSummary}>
                {accessSummary}
              </div>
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
                <div className="stat-label">Odometer</div>
                <div className="stat-val">
                  {formatNumber(detail.extra.odometer[0])} - {formatNumber(detail.extra.odometer[1])} km
                </div>
              </div>
            )}
          </div>

          {detail.extra && (
            <div className="extra-meta-box">
              {detail.extra.passes && detail.extra.passes.length > 0 && (
                <div className="extra-group">
                  <span className="extra-label">Akses</span>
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
                  <span className="extra-label">Tuning</span>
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
                  <span className="extra-label">BBM</span>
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

              {detail.extra.bodykits && detail.extra.bodykits.length > 0 && (
                <div className="extra-group">
                  <span className="extra-label">Bodykit</span>
                  <div className="chip-row">
                    {detail.extra.bodykits.map((bk) => (
                      <span key={bk} className="meta-chip is-accent">
                        {BODYKIT_LABELS[bk] ?? bk}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {((detail.extra.plates && detail.extra.plates.length > 0) ||
                (detail.extra.classes && detail.extra.classes.length > 0)) && (
                <div className="extra-group">
                  <span className="extra-label">Plat / Kelas</span>
                  <div className="chip-row">
                    {detail.extra.plates?.map((pl) => (
                      <span key={pl} className="meta-chip">
                        {PLATE_LABELS[pl] ?? pl}
                      </span>
                    ))}
                    {detail.extra.classes?.map((cls) => (
                      <span key={cls} className="meta-chip is-warn">
                        {CLASS_LABELS[cls] ?? cls}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {detail.extra.boxes && detail.extra.boxes.length > 0 && (
                <div className="extra-group">
                  <span className="extra-label">
                    <Gift className="ico-xs" aria-hidden="true" /> Drop Box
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
                <span>Perubahan ({recentChanges.length})</span>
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
                Teknis ({techKeys.length})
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
                <Wrench className="ico-xs ico-gap" aria-hidden="true" />
                Upgrade
              </button>
            )}
          </div>

          {activeTab === 'main' && (
            <div key="main" id="spec-pane-main" role="tabpanel" className="panel-enter">
              <SpecRows keys={mainKeys} props={detail.props} />
            </div>
          )}

          {activeTab === 'tech' && (
            <div key="tech" id="spec-pane-tech" role="tabpanel" className="panel-enter">
              <SpecRows keys={techKeys} props={detail.props} />
            </div>
          )}

          {activeTab === 'calc' && gameData && (
            <section
              key="calc"
              id="spec-pane-calc"
              role="tabpanel"
              className="calc-panel panel-enter"
              aria-label="Kalkulator upgrade"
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

                return (
                  <>
                    {!noMod && (
                      <div className="calc-controls">
                        <div className="calc-row">
                          <span className="extra-label">
                            Engine Internals {!canInternals ? '(N/A)' : ''}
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
                        <span className="mini-stat-label">Biaya Mod</span>
                        <strong className="mini-stat-val">{formatRupiah(modCost)}</strong>
                      </div>
                      <div className="mini-stat">
                        <span className="mini-stat-label">Total</span>
                        <strong className="mini-stat-val">{formatRupiah(totalCost)}</strong>
                      </div>
                    </div>
                  </>
                );
              })()}
            </section>
          )}
        </div>
      </section>

      {relatedCars.length > 0 && (
        <section className="rel-strip" aria-label={`Mobil lain di ${car.dealer}`}>
          <div className="rel-bar">
            <span>
              Lainnya di <strong>{car.dealer}</strong>
            </span>
            <Link className="flx-link" to={`/?dealer=${encodeURIComponent(car.dealer)}`}>
              Lihat semua
            </Link>
          </div>
          <ul className="rel-row">
            {relatedCars.map((item) => (
              <li key={item.slug}>
                <Link
                  className="rel-item"
                  to={`/car/${item.slug}`}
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
    </main>
  );
}
