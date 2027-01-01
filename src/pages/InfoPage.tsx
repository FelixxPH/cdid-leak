import {
  Briefcase,
  Car,
  Check,
  Clock,
  Download,
  ExternalLink,
  Fuel,
  Gauge,
  Info,
  Package,
  Search,
  ShoppingBag,
  Sparkles,
  Wrench,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  getCachedCatalog,
  getCachedGameData,
  loadCatalog,
  loadGameData,
  prefetchCarDetail,
} from '../lib/catalog';
import {
  LABELS,
  copyText,
  extractAssetId,
  formatCost,
  formatCountdown,
  formatNumber,
  formatRupiah,
  formatSpecValue,
  formatWibDateTime,
  isNewItem,
  isUpdatedItem,
} from '../lib/format';
import type { CarChange, CarSummary, CatalogData, EventAssetCategory, GameData } from '../types';

type InfoTab = 'umum' | 'modif' | 'produk' | 'stok' | 'aset';
type AssetFilter = EventAssetCategory | 'all' | 'horn';

const CATEGORY_LABELS: Record<AssetFilter, string> = {
  all: 'Semua',
  event: 'Event',
  rpTool: 'RP Tools',
  emote: 'Emote',
  npcVehicle: 'NPC Vehicle',
  plane: 'Plane',
  minigameMap: 'Minigame Map',
  sound: 'Sound',
  horn: 'Horn ID',
};

const PERF_MOD_KEYS: [string, string][] = [
  ['EngineInternalsStage1Price', 'Engine Internals Stage 1'],
  ['EngineInternalsStage2Price', 'Engine Internals Stage 2'],
  ['EngineInternalsStage3Price', 'Engine Internals Stage 3'],
  ['BFLevel1Price', 'Brake Force Level 1'],
  ['BFLevel2Price', 'Brake Force Level 2'],
  ['BFLevel3Price', 'Brake Force Level 3'],
  ['ECURemapStage1Price', 'ECU Remap Stage 1'],
  ['ECURemapStage2Price', 'ECU Remap Stage 2'],
  ['ECURemapStage3Price', 'ECU Remap Stage 3'],
  ['SingleTurboPrice', 'Single Turbo'],
  ['TwinTurboPrice', 'Twin Turbo'],
  ['NoTurboPrice', 'Lepas Turbo'],
  ['TurboBoostPrice', 'Turbo Boost'],
  ['SuperChargerPrice', 'Supercharger'],
  ['NoSuperChargerPrice', 'Lepas Supercharger'],
  ['SuperChargerBoostPrice', 'Supercharger Boost'],
  ['DeleteLimiter', 'Delete Limiter'],
  ['StiffnessPrice', 'Suspensi Stiffness'],
  ['PreCompPrice', 'Suspensi Pre-Comp'],
  ['DynoPrice', 'Dyno Test'],
];

const EXT_MOD_KEYS: [string, string][] = [
  ['FrontBumperPrice', 'Front Bumper'],
  ['RearBumperPrice', 'Rear Bumper'],
  ['RoofPrice', 'Roof'],
  ['LiveryPrice', 'Livery'],
  ['ColorPrice', 'Body Color'],
  ['ChromePrice', 'Chrome'],
  ['WindowColorPrice', 'Window Color'],
  ['RimsPrice', 'Velg (Rims)'],
  ['RimSizePrice', 'Ukuran Velg'],
  ['RimOffsetPrice', 'Offset Velg'],
  ['WheelOffsetPrice', 'Offset Ban'],
  ['CamberPrice', 'Camber'],
  ['TireTypePrice', 'Tipe Ban'],
  ['AddRemoveLipPrice', 'Pasang/Lepas Lip'],
  ['LipsColorPrice', 'Warna Lip'],
  ['LipsMaterialPrice', 'Material Lip'],
  ['LipSizePrice', 'Ukuran Lip'],
  ['LipOffsetPrice', 'Offset Lip'],
  ['CalipperColorPrice', 'Warna Kaliper'],
  ['BrakeOffsetPrice', 'Offset Rem'],
  ['LightPrice', 'Lampu'],
  ['BackfireColorPrice', 'Warna Backfire'],
  ['StickerPrice', 'Stiker'],
  ['HornPrice', 'Klakson'],
  ['PlatePrice', 'Plat Nomor'],
  ['PlateColorPrice', 'Warna Plat'],
  ['PlateMonthPrice', 'Bulan Plat'],
  ['PlateYearPrice', 'Tahun Plat'],
];

function downloadTextFile(filename: string, content: string, mime = 'text/plain;charset=utf-8') {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function StatusBadges({ added, updated }: { added?: number; updated?: number }) {
  const isNew = isNewItem(added);
  const isUpd = isUpdatedItem(updated);
  if (!isNew && !isUpd) return null;
  return (
    <span className="leak-badges">
      {isNew && <span className="badge-new">Baru</span>}
      {isUpd && <span className="badge-updated">Diubah</span>}
    </span>
  );
}

function InlineChanges({ changes }: { changes?: CarChange[] }) {
  if (!changes || changes.length === 0) return null;
  return (
    <div className="leak-diff-list">
      {changes.slice(0, 6).map((c) => (
        <div key={c.field} className="change-row">
          <span className="change-field">{LABELS[c.field] ?? c.field}</span>
          <span className="change-vals">
            <span className="change-old">{formatSpecValue(c.field, c.old)}</span>
            <span className="change-arrow" aria-hidden="true">→</span>
            <span className="change-new">{formatSpecValue(c.field, c.new)}</span>
          </span>
        </div>
      ))}
    </div>
  );
}

function MiniCarCard({ car }: { car: CarSummary }) {
  return (
    <Link
      className="leak-car-card"
      to={`/car/${car.slug}`}
      onMouseEnter={() => prefetchCarDetail(car.slug)}
      onFocus={() => prefetchCarDetail(car.slug)}
    >
      <div className="leak-car-thumb">
        {car.imgId ? (
          <img
            src={`/assets/${car.imgId}.webp`}
            alt={car.name}
            width={140}
            height={92}
            loading="lazy"
            decoding="async"
          />
        ) : (
          <Car size={18} strokeWidth={1.5} aria-hidden="true" />
        )}
      </div>
      <div className="leak-car-body">
        <div className="leak-car-name" title={car.name}>
          {car.name}
        </div>
        <div className="leak-car-meta">
          <span>{car.dealer}</span>
          <span>{formatCost(car.cost)}</span>
        </div>
      </div>
    </Link>
  );
}

export function InfoPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [catalog, setCatalog] = useState<CatalogData | null>(() => getCachedCatalog());
  const [gameData, setGameData] = useState<GameData | null>(() => getCachedGameData());
  const [loading, setLoading] = useState(() => !getCachedCatalog() || !getCachedGameData());

  const tabRaw = searchParams.get('tab');
  const activeTab: InfoTab =
    tabRaw === 'modif' || tabRaw === 'produk' || tabRaw === 'stok' || tabRaw === 'aset'
      ? tabRaw
      : 'umum';

  const [modQuery, setModQuery] = useState('');
  const [stockQuery, setStockQuery] = useState('');
  const [assetCat, setAssetCat] = useState<AssetFilter>('all');
  const [assetOnlyRecent, setAssetOnlyRecent] = useState(false);
  const [assetQuery, setAssetQuery] = useState('');
  const [countdownText, setCountdownText] = useState('');
  const [copiedId, setCopiedId] = useState<string | null>(null);

  useEffect(() => {
    document.title = 'Info CDID | CDID Leak - LixLabs';
    let active = true;
    const tasks: Promise<unknown>[] = [];
    if (!getCachedCatalog()) {
      tasks.push(
        loadCatalog().then((c) => {
          if (active) setCatalog(c);
        }),
      );
    }
    if (!getCachedGameData()) {
      tasks.push(
        loadGameData().then((g) => {
          if (active) setGameData(g);
        }),
      );
    }
    if (tasks.length === 0) {
      setLoading(false);
      return;
    }
    setLoading(true);
    Promise.all(tasks).finally(() => {
      if (active) setLoading(false);
    });
    return () => {
      active = false;
    };
  }, []);

  const carPack = gameData?.carPack ?? null;
  useEffect(() => {
    if (!carPack?.ends) {
      setCountdownText('');
      return;
    }
    const sync = () => setCountdownText(formatCountdown(carPack.ends));
    sync();
    const timer = window.setInterval(sync, 30000);
    return () => window.clearInterval(timer);
  }, [carPack?.ends]);

  const setTab = (tab: InfoTab) => {
    const next = new URLSearchParams(searchParams);
    if (tab === 'umum') next.delete('tab');
    else next.set('tab', tab);
    setSearchParams(next, { replace: true });
  };

  const handleCopy = async (text: string) => {
    const ok = await copyText(text);
    if (!ok) return;
    setCopiedId(text);
    window.setTimeout(() => setCopiedId((cur) => (cur === text ? null : cur)), 1300);
  };

  const buildSoundPayload = () => {
    const sounds = (gameData?.eventAssets ?? [])
      .filter((it) => it.category === 'sound')
      .map((it) => {
        const aid = it.assetId ?? extractAssetId(it.detail);
        return {
          name: it.name,
          id: aid ?? null,
          rbxassetid: aid ? `rbxassetid://${aid}` : null,
          url: aid ? `https://create.roblox.com/store/asset/${aid}` : null,
        };
      });
    const hornPack = (gameData?.horns?.hornPack ?? []).map((id) => ({
      name: `HornPack_${id}`,
      id: String(id),
      rbxassetid: `rbxassetid://${id}`,
      url: `https://create.roblox.com/store/asset/${id}`,
    }));
    const busHorn = (gameData?.horns?.busHorn ?? []).map((id) => ({
      name: `BusHorn_${id}`,
      id: String(id),
      rbxassetid: `rbxassetid://${id}`,
      url: `https://create.roblox.com/store/asset/${id}`,
    }));
    return { sounds, hornPack, busHorn };
  };

  const handleDownloadSoundTxt = () => {
    const { sounds, hornPack, busHorn } = buildSoundPayload();
    const lines: string[] = [
      '# CDID Sound & Horn IDs',
      '',
      '## Horn Pack',
      ...hornPack.map((h) => `${h.name} | ${h.id} | ${h.rbxassetid} | ${h.url}`),
      '',
      '## Bus Horn',
      ...busHorn.map((h) => `${h.name} | ${h.id} | ${h.rbxassetid} | ${h.url}`),
      '',
      '## Sounds',
      ...sounds.map((s) =>
        s.id ? `${s.name} | ${s.id} | ${s.rbxassetid} | ${s.url}` : `${s.name} | (kosong)`,
      ),
    ];
    downloadTextFile('cdid-sound-ids.txt', `${lines.join('\n')}\n`);
  };

  const handleDownloadSoundJson = () => {
    downloadTextFile(
      'cdid-sound-ids.json',
      JSON.stringify(buildSoundPayload(), null, 2),
      'application/json;charset=utf-8',
    );
  };

  const handleDownloadSingleId = (name: string, id: string) => {
    const safeName = name.toLowerCase().replace(/[^a-z0-9_-]+/g, '-') || 'sound';
    const content = [
      `Name: ${name}`,
      `AssetId: ${id}`,
      `RobloxId: rbxassetid://${id}`,
      `URL: https://create.roblox.com/store/asset/${id}`,
    ].join('\n');
    downloadTextFile(`${safeName}-${id}.txt`, `${content}\n`);
  };

  const fuelEntries = useMemo(() => {
    if (!gameData) return [];
    return Object.entries(gameData.fuelPrices).sort((a, b) => a[1] - b[1]);
  }, [gameData]);

  const odometerEntries = gameData?.odometer ?? [];

  const perfModsFiltered = useMemo(() => {
    const vp = gameData?.vehiclePrices ?? {};
    const q = modQuery.trim().toLowerCase();
    return PERF_MOD_KEYS.filter(([k, lbl]) => {
      if (!(k in vp)) return false;
      if (!q) return true;
      return lbl.toLowerCase().includes(q) || k.toLowerCase().includes(q);
    }).map(([k, lbl]) => ({ key: k, label: lbl, price: vp[k] }));
  }, [gameData, modQuery]);

  const extModsFiltered = useMemo(() => {
    const vp = gameData?.vehiclePrices ?? {};
    const q = modQuery.trim().toLowerCase();
    return EXT_MOD_KEYS.filter(([k, lbl]) => {
      if (!(k in vp)) return false;
      if (!q) return true;
      return lbl.toLowerCase().includes(q) || k.toLowerCase().includes(q);
    }).map(([k, lbl]) => ({ key: k, label: lbl, price: vp[k] }));
  }, [gameData, modQuery]);

  const stockNew = useMemo(() => {
    const q = stockQuery.trim().toLowerCase();
    return (gameData?.limitedStock.new ?? []).filter(
      (s) => !q || s.key.toLowerCase().includes(q),
    );
  }, [gameData, stockQuery]);

  const stockArchive = useMemo(() => {
    const q = stockQuery.trim().toLowerCase();
    return (gameData?.limitedStock.archive ?? []).filter(
      (s) => !q || s.key.toLowerCase().includes(q),
    );
  }, [gameData, stockQuery]);

  const hornItems = useMemo(() => {
    const list: { group: string; id: string }[] = [];
    for (const id of gameData?.horns?.hornPack ?? []) {
      list.push({ group: 'Horn Pack', id: String(id) });
    }
    for (const id of gameData?.horns?.busHorn ?? []) {
      list.push({ group: 'Bus Horn', id: String(id) });
    }
    return list;
  }, [gameData]);

  const filteredAssets = useMemo(() => {
    const list = gameData?.eventAssets ?? [];
    const q = assetQuery.trim().toLowerCase();
    if (assetCat === 'horn') return [];
    return list.filter((it) => {
      if (assetCat !== 'all' && it.category !== assetCat) return false;
      if (assetOnlyRecent && !isNewItem(it.added) && !isUpdatedItem(it.updated)) return false;
      if (q && !`${it.name} ${it.detail} ${it.key}`.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [gameData, assetCat, assetOnlyRecent, assetQuery]);

  const filteredHorns = useMemo(() => {
    if (assetCat !== 'all' && assetCat !== 'horn') return [];
    if (assetOnlyRecent) return [];
    const q = assetQuery.trim().toLowerCase();
    return hornItems.filter(
      (h) => !q || h.id.includes(q) || h.group.toLowerCase().includes(q),
    );
  }, [hornItems, assetCat, assetOnlyRecent, assetQuery]);

  if (loading) {
    return (
      <main id="main" className="wrap compact-main" aria-busy="true">
        <div className="skeleton-line short" />
        <div className="skeleton-card mt-sm">
          <div className="skeleton-media" />
        </div>
      </main>
    );
  }

  if (!gameData) {
    return (
      <main id="main" className="wrap nf-main page-enter">
        <h1 className="nf-title">Data info belum tersedia</h1>
        <p className="nf-desc">Coba lagi nanti atau kembali ke daftar mobil.</p>
        <Link className="btn btn-primary" to="/">
          Kembali ke mobil
        </Link>
      </main>
    );
  }

  const vp = gameData.vehiclePrices;
  const gachaMeta = gameData.gacha.meta;
  const placeVersion = gameData.meta.placeVersion ?? 0;
  const placeId = gameData.meta.placeId ?? 0;
  const updatedMs = gameData.meta.dumpedAt ? gameData.meta.dumpedAt * 1000 : gameData.meta.updatedMs;

  return (
    <main id="main" className="wrap compact-main page-enter">
      <div className="compact-bar">
        <div className="compact-bar-title">
          <h1 className="compact-h1">Info CDID</h1>
          <span className="muted-sm">
            {placeVersion > 0 ? `v${placeVersion}` : ''}
            {placeId > 0 ? ` · PlaceId ${placeId}` : ''}
          </span>
        </div>

        <div className="pill-tabs" role="tablist" aria-label="Kategori info">
          {(
            [
              ['umum', 'Umum & BBM'],
              ['modif', 'Harga Modif'],
              ['produk', 'Produk & Job'],
              ['stok', 'Limited Stock'],
              ['aset', 'Event & Aset'],
            ] as const
          ).map(([id, lbl]) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={activeTab === id}
              className={activeTab === id ? 'pill-tab is-active' : 'pill-tab'}
              onClick={() => setTab(id)}
            >
              {lbl}
            </button>
          ))}
        </div>
      </div>

      {activeTab === 'umum' && (
        <section className="info-split panel-enter">
          <div className="panel-scroll info-scroll info-col">
            <div className="compact-panel leak-pane">
              <h2 className="leak-block-title">
                <Info size={15} aria-hidden="true" />
                Ringkasan Game
              </h2>
              <div className="info-kv-grid">
                <div className="mini-stat">
                  <span className="mini-stat-label">Place ID</span>
                  <strong className="mini-stat-val tabular">{placeId || '-'}</strong>
                </div>
                <div className="mini-stat">
                  <span className="mini-stat-label">Place Version</span>
                  <strong className="mini-stat-val tabular">{placeVersion ? `v${placeVersion}` : '-'}</strong>
                </div>
                <div className="mini-stat">
                  <span className="mini-stat-label">Total Mobil</span>
                  <strong className="mini-stat-val tabular">{formatNumber(catalog?.cars.length ?? 0)}</strong>
                </div>
                <div className="mini-stat">
                  <span className="mini-stat-label">Dealership</span>
                  <strong className="mini-stat-val tabular">{formatNumber(catalog?.dealers.length ?? 0)}</strong>
                </div>
                <div className="mini-stat">
                  <span className="mini-stat-label">Velg</span>
                  <strong className="mini-stat-val tabular">{formatNumber(gameData.rims?.length ?? 0)}</strong>
                </div>
                <div className="mini-stat">
                  <span className="mini-stat-label">Box Gacha</span>
                  <strong className="mini-stat-val tabular">{formatNumber(gameData.gacha.boxes.length)}</strong>
                </div>
                <div className="mini-stat">
                  <span className="mini-stat-label">Gamepass</span>
                  <strong className="mini-stat-val tabular">{formatNumber(gameData.products.gamepass.length)}</strong>
                </div>
                <div className="mini-stat">
                  <span className="mini-stat-label">Job</span>
                  <strong className="mini-stat-val tabular">{formatNumber(gameData.jobs.list.length)}</strong>
                </div>
                <div className="mini-stat">
                  <span className="mini-stat-label">Event &amp; Aset</span>
                  <strong className="mini-stat-val tabular">{formatNumber(gameData.eventAssets?.length ?? 0)}</strong>
                </div>
              </div>
              <p className="leak-row-sub">
                Update terakhir: {formatWibDateTime(updatedMs, false)}
              </p>
            </div>

            <div className="compact-panel leak-pane">
              <h2 className="leak-block-title">
                <Gauge size={15} aria-hidden="true" />
                Mekanik Game
              </h2>
              <div className="leak-table-wrap">
                <table className="leak-table">
                  <tbody>
                    <tr>
                      <td>Slot Garasi Default</td>
                      <td className="tabular">{formatNumber(vp.CarSlotDefault ?? 12)} slot</td>
                    </tr>
                    <tr>
                      <td>Slot Pass 1 / Pass 2 / Pass 3</td>
                      <td className="tabular">
                        {formatNumber(vp.CarSlotPass1 ?? 28)} / {formatNumber(vp.CarSlotPass2 ?? 75)} / {formatNumber(vp.CarSlotPass3 ?? 1000)}
                      </td>
                    </tr>
                    <tr>
                      <td>Drive to Earn (&lt; 100 km/h)</td>
                      <td className="tabular">{formatRupiah(vp.DriveUnder100 ?? 25000)} / {vp.DriveTime ?? 60} dtk</td>
                    </tr>
                    <tr>
                      <td>Drive to Earn (&gt;= 100 km/h)</td>
                      <td className="tabular">{formatRupiah(vp.DriveOver100 ?? 15000)} / {vp.DriveTime ?? 60} dtk</td>
                    </tr>
                    <tr>
                      <td>Harga Jual Mobil (SellRate)</td>
                      <td className="tabular">{Math.round((vp.SellRate ?? 0.8) * 100)}%</td>
                    </tr>
                    <tr>
                      <td>HP Multiplier (Stage 1 / 2 / 3)</td>
                      <td className="tabular">
                        {vp.HorsepowerLevel1 ?? 1.1}x / {vp.HorsepowerLevel2 ?? 1.3}x / {vp.HorsepowerLevel3 ?? 1.5}x
                      </td>
                    </tr>
                    <tr>
                      <td>Brake Force (+ Level 1 / 2 / 3)</td>
                      <td className="tabular">
                        +{formatNumber(vp.BrakeforceLevel1 ?? 300)} / +{formatNumber(vp.BrakeforceLevel2 ?? 750)} / +{formatNumber(vp.BrakeforceLevel3 ?? 1500)}
                      </td>
                    </tr>
                    <tr>
                      <td>Harga Common / Daily Box</td>
                      <td className="tabular">
                        {formatRupiah(Number(gachaMeta.CommonBoxPrice ?? 100000000))} / {formatRupiah(Number(gachaMeta.DailyBoxPrice ?? 100000000))}
                      </td>
                    </tr>
                    <tr>
                      <td>Harga Minigame Box / Crates</td>
                      <td className="tabular">
                        {formatNumber(Number(gachaMeta.MinigameBoxPrice ?? 20))} Poin / {formatNumber(Number(gachaMeta.Crates ?? 45))} R$
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            {carPack && (
              <div className="leak-pack-card">
                <div className="leak-pack-head">
                  <div>
                    <h2 className="leak-block-title">
                      <Package size={15} aria-hidden="true" />
                      CarPack Aktif
                      <StatusBadges added={carPack.added} updated={carPack.updated} />
                    </h2>
                    <p className="leak-row-sub">
                      ID #{carPack.productId ?? '-'} · Normal {formatNumber(carPack.priceBefore)} R$ · Share {Math.round(carPack.ownedShare * 100)}%
                    </p>
                  </div>
                  {carPack.ends > 0 && (
                    <div className="leak-countdown">
                      <Clock size={14} aria-hidden="true" />
                      <span>{countdownText}</span>
                    </div>
                  )}
                </div>
                <div className="leak-car-grid">
                  {carPack.cars.map((pc) => {
                    const car = pc.slug ? catalog?.slugMap.get(pc.slug) : null;
                    if (car) return <MiniCarCard key={pc.key} car={car} />;
                    return (
                      <div key={pc.key} className="leak-car-card is-placeholder">
                        <div className="leak-car-body">
                          <div className="leak-car-name">{pc.key}</div>
                          <div className="leak-car-meta">Belum ada di katalog</div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          <div className="panel-scroll info-scroll info-col">
            <div className="compact-panel leak-pane">
              <h2 className="leak-block-title">
                <Fuel size={15} aria-hidden="true" />
                Harga BBM ({fuelEntries.length})
              </h2>
              <div className="leak-table-wrap">
                <table className="leak-table">
                  <thead>
                    <tr>
                      <th>Tipe BBM</th>
                      <th>Harga / Liter</th>
                    </tr>
                  </thead>
                  <tbody>
                    {fuelEntries.map(([name, price]) => (
                      <tr key={name}>
                        <td>{name}</td>
                        <td className="tabular">{formatRupiah(price)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {odometerEntries.length > 0 && (
              <div className="compact-panel leak-pane">
                <h2 className="leak-block-title">Odometer Dealership ({odometerEntries.length})</h2>
                <div className="leak-table-wrap">
                  <table className="leak-table">
                    <thead>
                      <tr>
                        <th>Dealership</th>
                        <th>Rentang Odometer</th>
                      </tr>
                    </thead>
                    <tbody>
                      {odometerEntries.map((o) => (
                        <tr key={o.dealer}>
                          <td>{o.dealer}</td>
                          <td className="tabular">
                            {formatNumber(o.min)} – {formatNumber(o.max)} km
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </section>
      )}

      {activeTab === 'modif' && (
        <section className="compact-panel leak-pane panel-enter">
          <div className="leak-pane-head is-wrap">
            <h2 className="leak-block-title">
              <Wrench size={15} aria-hidden="true" />
              Daftar Harga Modifikasi (Referensi)
            </h2>
            <label className="leak-search">
              <Search size={14} aria-hidden="true" />
              <input
                className="ctl-input"
                type="search"
                placeholder="Cari item modif..."
                value={modQuery}
                onChange={(e) => setModQuery(e.target.value)}
              />
            </label>
          </div>

          <div className="info-split">
            <div className="panel-scroll info-scroll">
              <div className="leak-subhead">Performa &amp; Tuning ({perfModsFiltered.length})</div>
              <div className="leak-table-wrap">
                <table className="leak-table">
                  <thead>
                    <tr>
                      <th>Modifikasi</th>
                      <th>Harga</th>
                    </tr>
                  </thead>
                  <tbody>
                    {perfModsFiltered.map((m) => (
                      <tr key={m.key}>
                        <td>{m.label}</td>
                        <td className="tabular">{formatRupiah(m.price)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="panel-scroll info-scroll">
              <div className="leak-subhead">Eksterior, Velg &amp; Plat ({extModsFiltered.length})</div>
              <div className="leak-table-wrap">
                <table className="leak-table">
                  <thead>
                    <tr>
                      <th>Modifikasi</th>
                      <th>Harga</th>
                    </tr>
                  </thead>
                  <tbody>
                    {extModsFiltered.map((m) => (
                      <tr key={m.key}>
                        <td>{m.label}</td>
                        <td className="tabular">{formatRupiah(m.price)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </section>
      )}

      {activeTab === 'produk' && (
        <section className="info-split panel-enter">
          <div className="compact-panel leak-pane">
            <h2 className="leak-block-title">
              <ShoppingBag size={15} aria-hidden="true" />
              Gamepass ({formatNumber(gameData.products.gamepass.length)})
            </h2>
            <div className="panel-scroll info-scroll">
              <div className="leak-gp-grid">
                {gameData.products.gamepass.map((gp) => (
                  <article key={gp.key} className="leak-gp-card">
                    <div className="leak-gp-thumb">
                      {gp.imgId ? (
                        <img
                          src={`/assets/${gp.imgId}.webp`}
                          alt={gp.name}
                          width={48}
                          height={48}
                          loading="lazy"
                          decoding="async"
                        />
                      ) : (
                        <ShoppingBag size={18} aria-hidden="true" />
                      )}
                    </div>
                    <div className="leak-gp-body">
                      <div className="leak-gp-title">
                        <strong>{gp.name}</strong>
                        <span className="tabular leak-price">{formatNumber(gp.price)} R$</span>
                      </div>
                      <p className="leak-row-sub">{gp.description}</p>
                      <span className="leak-row-sub tabular">ID: {gp.id}</span>
                      <StatusBadges added={gp.added} updated={gp.updated} />
                      <InlineChanges changes={gp.changes} />
                    </div>
                  </article>
                ))}
              </div>
            </div>
          </div>

          <div className="compact-panel leak-pane">
            <h2 className="leak-block-title">
              <Briefcase size={15} aria-hidden="true" />
              Produk, Job &amp; Minigame
            </h2>
            <div className="panel-scroll info-scroll">
              <div className="leak-subhead">Box &amp; Currency</div>
              <div className="leak-table-wrap">
                <table className="leak-table">
                  <thead>
                    <tr>
                      <th>Tipe</th>
                      <th>Nama</th>
                      <th>Harga</th>
                      <th>Info</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {gameData.products.box.map((bx) => (
                      <tr key={`box:${bx.key}`}>
                        <td>Box</td>
                        <td>{bx.name}</td>
                        <td className="tabular">{formatNumber(bx.price)} R$</td>
                        <td>{bx.gachaType}</td>
                        <td><StatusBadges added={bx.added} updated={bx.updated} /></td>
                      </tr>
                    ))}
                    {gameData.products.currency.map((cur) => (
                      <tr key={`cur:${cur.key}`}>
                        <td>Cash</td>
                        <td>{cur.name}</td>
                        <td className="tabular">{formatNumber(cur.price)} R$</td>
                        <td className="tabular">{formatRupiah(cur.ratePerRobux)}/R$</td>
                        <td><StatusBadges added={cur.added} updated={cur.updated} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="leak-subhead">
                Job (Mult {gameData.jobs.multiplier}x · GP +{Math.round(gameData.jobs.gamepassBonus * 100)}%)
              </div>
              <div className="leak-table-wrap">
                <table className="leak-table">
                  <thead>
                    <tr>
                      <th>Nama</th>
                      <th>Gaji Dasar</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {gameData.jobs.list.map((j) => (
                      <tr key={j.key}>
                        <td>{j.name}</td>
                        <td className="tabular">{formatRupiah(j.salary)}</td>
                        <td><StatusBadges added={j.added} updated={j.updated} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {gameData.minigame?.SETTINGS && (
                <>
                  <div className="leak-subhead">Pengaturan Minigame</div>
                  <div className="info-kv-grid">
                    <div className="mini-stat">
                      <span className="mini-stat-label">Min / Max Player</span>
                      <strong className="mini-stat-val tabular">
                        {gameData.minigame.SETTINGS.MINIMUM_PLAYER ?? '-'} / {gameData.minigame.SETTINGS.MAXIMUM_PLAYER ?? '-'}
                      </strong>
                    </div>
                    <div className="mini-stat">
                      <span className="mini-stat-label">Max Round</span>
                      <strong className="mini-stat-val tabular">
                        {gameData.minigame.SETTINGS.MAXIMUM_ROUND ?? '-'}
                      </strong>
                    </div>
                    <div className="mini-stat">
                      <span className="mini-stat-label">Prep Time</span>
                      <strong className="mini-stat-val tabular">
                        {gameData.minigame.SETTINGS.MINIGAME_PREPARING_TIME ?? '-'} dtk
                      </strong>
                    </div>
                    <div className="mini-stat">
                      <span className="mini-stat-label">Min Stop Game</span>
                      <strong className="mini-stat-val tabular">
                        {gameData.minigame.SETTINGS.PLAYER_LEFT_AMOUNT_TO_STOP_GAME ?? '-'} player
                      </strong>
                    </div>
                  </div>
                </>
              )}

              {gameData.minigame?.Reward && (
                <>
                  <div className="leak-subhead">
                    Minigame Rewards
                    <StatusBadges added={gameData.minigame.added} updated={gameData.minigame.updated} />
                  </div>
                  <div className="leak-table-wrap">
                    <table className="leak-table">
                      <thead>
                        <tr>
                          <th>Server</th>
                          <th>Win</th>
                          <th>Draw</th>
                          <th>Lose</th>
                          <th>Poin (W/D/L)</th>
                        </tr>
                      </thead>
                      <tbody>
                        {(['PublicServer', 'PrivateServer'] as const).map((tierKey) => {
                          const t = gameData.minigame.Reward?.[tierKey];
                          if (!t) return null;
                          return (
                            <tr key={tierKey}>
                              <td>{tierKey === 'PublicServer' ? 'Public' : 'Private'}</td>
                              <td className="tabular">{formatRupiah(t.WIN_CASH_REWARD)}</td>
                              <td className="tabular">{formatRupiah(t.DRAW_CASH_REWARD)}</td>
                              <td className="tabular">{formatRupiah(t.LOSE_CASH_REWARD)}</td>
                              <td className="tabular">
                                {t.WIN_POINT_REWARD ?? 0}/{t.DRAW_POINT_REWARD ?? 0}/{t.LOSE_POINT_REWARD ?? 0}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
            </div>
          </div>
        </section>
      )}

      {activeTab === 'stok' && (
        <section className="compact-panel leak-pane panel-enter">
          <div className="leak-pane-head is-wrap">
            <h2 className="leak-block-title">
              <Sparkles size={15} aria-hidden="true" />
              Limited Stock ({formatNumber(stockNew.length + stockArchive.length)})
            </h2>
            <label className="leak-search">
              <Search size={14} aria-hidden="true" />
              <input
                className="ctl-input"
                type="search"
                placeholder="Cari mobil limited stock..."
                value={stockQuery}
                onChange={(e) => setStockQuery(e.target.value)}
              />
            </label>
          </div>
          <div className="panel-scroll info-scroll">
            {stockNew.length > 0 && (
              <div className="leak-subhead">New Limited Stock ({formatNumber(stockNew.length)})</div>
            )}
            {stockNew.map((s) => (
              <div key={`new:${s.key}`} className="leak-row">
                <div>
                  {s.slug ? (
                    <Link to={`/car/${s.slug}`} className="flx-link">
                      {s.key}
                    </Link>
                  ) : (
                    <strong>{s.key}</strong>
                  )}
                  <StatusBadges added={s.added} updated={s.updated} />
                  <InlineChanges changes={s.changes} />
                </div>
                <span className="leak-stock-pill tabular">{formatNumber(s.stock)}</span>
              </div>
            ))}
            {stockArchive.length > 0 && (
              <div className="leak-subhead">Archive Limited Stock ({formatNumber(stockArchive.length)})</div>
            )}
            {stockArchive.map((s) => (
              <div key={`arc:${s.key}`} className="leak-row">
                <div>
                  {s.slug ? (
                    <Link to={`/car/${s.slug}`} className="flx-link">
                      {s.key}
                    </Link>
                  ) : (
                    <strong>{s.key}</strong>
                  )}
                  <StatusBadges added={s.added} updated={s.updated} />
                  <InlineChanges changes={s.changes} />
                </div>
                <span className="leak-stock-pill tabular">{formatNumber(s.stock)}</span>
              </div>
            ))}
            {stockNew.length === 0 && stockArchive.length === 0 && (
              <p className="muted-sm pad-sm">Tidak ada entri cocok.</p>
            )}
          </div>
        </section>
      )}

      {activeTab === 'aset' && (
        <section className="compact-panel leak-pane panel-enter">
          <div className="leak-pane-head is-wrap">
            <label className="leak-search">
              <Search size={14} aria-hidden="true" />
              <input
                className="ctl-input"
                type="search"
                placeholder="Cari aset event, RP tool, emote, horn ID..."
                value={assetQuery}
                onChange={(e) => setAssetQuery(e.target.value)}
              />
            </label>
            <div className="chip-row">
              {(Object.keys(CATEGORY_LABELS) as AssetFilter[]).map((cat) => (
                <button
                  key={cat}
                  type="button"
                  className={assetCat === cat ? 'meta-chip is-accent is-btn' : 'meta-chip is-btn'}
                  onClick={() => setAssetCat(cat)}
                >
                  {CATEGORY_LABELS[cat]}
                </button>
              ))}
              <label className="toggle-chip">
                <input
                  type="checkbox"
                  checked={assetOnlyRecent}
                  onChange={(e) => setAssetOnlyRecent(e.target.checked)}
                />
                <span>Baru/Diubah</span>
              </label>
              <button
                type="button"
                className="btn btn-quiet btn-sm"
                onClick={handleDownloadSoundTxt}
              >
                <Download size={13} aria-hidden="true" />
                <span>Unduh ID (.txt)</span>
              </button>
              <button
                type="button"
                className="btn btn-quiet btn-sm"
                onClick={handleDownloadSoundJson}
              >
                <Download size={13} aria-hidden="true" />
                <span>Unduh JSON</span>
              </button>
            </div>
          </div>

          <div className="panel-scroll info-scroll">
            {filteredAssets.length === 0 && filteredHorns.length === 0 ? (
              <p className="muted-sm pad-sm">Tidak ada aset yang cocok.</p>
            ) : (
              <div className="leak-asset-grid">
                {filteredAssets.map((it) => {
                  const aid =
                    it.assetId ??
                    (it.category === 'sound' || it.category === 'emote'
                      ? extractAssetId(it.detail)
                      : null);
                  const rbxId = aid ? `rbxassetid://${aid}` : null;
                  const subText =
                    it.category === 'sound' && !aid
                      ? 'Sound · Tanpa SoundId'
                      : it.category === 'sound' && aid
                        ? 'Sound'
                        : it.category === 'emote' && aid
                          ? 'Emote'
                          : `${CATEGORY_LABELS[it.category]} · ${it.detail}`;
                  return (
                    <div key={`${it.category}:${it.key}`} className="leak-asset-item">
                      <div className="leak-asset-title">
                        <strong title={it.name}>{it.name}</strong>
                        <StatusBadges added={it.added} updated={it.updated} />
                      </div>
                      <span className="leak-row-sub" title={subText}>{subText}</span>
                      {aid && rbxId && (
                        <div className="asset-actions">
                          <button
                            type="button"
                            className="asset-action-btn media-id"
                            onClick={() => handleCopy(aid)}
                            title="Salin Asset ID"
                          >
                            {copiedId === aid ? <Check size={11} aria-hidden="true" /> : null}
                            <span>{copiedId === aid ? 'Tersalin' : `#${aid}`}</span>
                          </button>
                          <button
                            type="button"
                            className="asset-action-btn"
                            onClick={() => handleCopy(rbxId)}
                            title="Salin rbxassetid://"
                          >
                            <span>{copiedId === rbxId ? 'Tersalin' : 'rbx://'}</span>
                          </button>
                          <a
                            className="asset-action-btn"
                            href={`https://create.roblox.com/store/asset/${aid}`}
                            target="_blank"
                            rel="noopener noreferrer"
                            title="Buka di Roblox"
                          >
                            <ExternalLink size={11} aria-hidden="true" />
                          </a>
                          <button
                            type="button"
                            className="asset-action-btn"
                            onClick={() => handleDownloadSingleId(it.name, aid)}
                            title="Unduh file ID (.txt)"
                          >
                            <Download size={11} aria-hidden="true" />
                          </button>
                        </div>
                      )}
                      <InlineChanges changes={it.changes} />
                    </div>
                  );
                })}
                {filteredHorns.map((h) => {
                  const rbxId = `rbxassetid://${h.id}`;
                  return (
                    <div key={`${h.group}:${h.id}`} className="leak-asset-item">
                      <div className="leak-asset-title">
                        <strong>{h.group}</strong>
                      </div>
                      <span className="leak-row-sub">Audio ID klakson</span>
                      <div className="asset-actions">
                        <button
                          type="button"
                          className="asset-action-btn media-id"
                          onClick={() => handleCopy(h.id)}
                          title="Salin Asset ID"
                        >
                          {copiedId === h.id ? <Check size={11} aria-hidden="true" /> : null}
                          <span>{copiedId === h.id ? 'Tersalin' : `#${h.id}`}</span>
                        </button>
                        <button
                          type="button"
                          className="asset-action-btn"
                          onClick={() => handleCopy(rbxId)}
                          title="Salin rbxassetid://"
                        >
                          <span>{copiedId === rbxId ? 'Tersalin' : 'rbx://'}</span>
                        </button>
                        <a
                          className="asset-action-btn"
                          href={`https://create.roblox.com/store/asset/${h.id}`}
                          target="_blank"
                          rel="noopener noreferrer"
                          title="Buka di Roblox"
                        >
                          <ExternalLink size={11} aria-hidden="true" />
                        </a>
                        <button
                          type="button"
                          className="asset-action-btn"
                          onClick={() => handleDownloadSingleId(h.group, h.id)}
                          title="Unduh file ID (.txt)"
                        >
                          <Download size={11} aria-hidden="true" />
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </section>
      )}
    </main>
  );
}
