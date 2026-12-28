import { m } from 'framer-motion';
import { Briefcase, Clock, Fuel, Package, Search, ShoppingBag, Wrench } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  getCachedCatalog,
  getCachedGameData,
  loadCatalog,
  loadGameData,
} from '../lib/catalog';
import { formatNumber, formatRupiah } from '../lib/format';
import type { CatalogData, GameData } from '../types';

const EASE = [0.16, 1, 0.3, 1] as const;
type GuideTab = 'pack' | 'jobs' | 'shop' | 'mods';

const PRICE_LABELS: Record<string, string> = {
  SingleTurboPrice: 'Single Turbo',
  TwinTurboPrice: 'Twin Turbo',
  SuperChargerPrice: 'Supercharger',
  ECURemapStage1Price: 'ECU Remap Stage 1',
  ECURemapStage2Price: 'ECU Remap Stage 2',
  ECURemapStage3Price: 'ECU Remap Stage 3',
  EngineInternalsStage1Price: 'Engine Internals Stage 1',
  EngineInternalsStage2Price: 'Engine Internals Stage 2',
  EngineInternalsStage3Price: 'Engine Internals Stage 3',
  BFLevel1Price: 'Brake Force Level 1',
  BFLevel2Price: 'Brake Force Level 2',
  BFLevel3Price: 'Brake Force Level 3',
  DeleteLimiter: 'Delete Limiter',
  ColorPrice: 'Cat / Warna',
  LiveryPrice: 'Livery',
  RimsPrice: 'Velg / Rims',
  WindowColorPrice: 'Kaca Film',
  PlatePrice: 'Plat Nomor',
  PlateColorPrice: 'Warna Plat',
  TireTypePrice: 'Tipe Ban',
  FrontBumperPrice: 'Bumper Depan',
  RearBumperPrice: 'Bumper Belakang',
  RoofPrice: 'Atap / Roof',
  StiffnessPrice: 'Stiffness Suspensi',
  PreCompPrice: 'Pre-Comp Suspensi',
  HornPrice: 'Klakson',
};

function formatCountdown(endsUnix: number, nowMs: number): string {
  const diff = Math.floor(endsUnix - nowMs / 1000);
  if (diff <= 0) return 'Berakhir';
  const days = Math.floor(diff / 86400);
  const hrs = Math.floor((diff % 86400) / 3600);
  const mins = Math.floor((diff % 3600) / 60);
  const secs = diff % 60;
  if (days > 0) return `${days}h ${hrs}j ${mins}m ${secs}d`;
  return `${hrs}j ${mins}m ${secs}d`;
}

export function GuidePage() {
  const [gameData, setGameData] = useState<GameData | null>(() => getCachedGameData());
  const [catalog, setCatalog] = useState<CatalogData | null>(() => getCachedCatalog());
  const [loading, setLoading] = useState(() => !getCachedGameData());
  const [tab, setTab] = useState<GuideTab>('pack');
  const [hasJobPass, setHasJobPass] = useState(false);
  const [stockQuery, setStockQuery] = useState('');
  const [nowMs, setNowMs] = useState(() => Date.now());

  useEffect(() => {
    document.title = 'Panduan CDID: Car Pack, Job, Gamepass & Modif | LixLabs';
    const timer = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([
      gameData ? Promise.resolve(gameData) : loadGameData(),
      catalog ? Promise.resolve(catalog) : loadCatalog(),
    ])
      .then(([gd, cat]) => {
        if (!active) return;
        setGameData(gd);
        setCatalog(cat);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [gameData, catalog]);

  const bestCurrencyRate = useMemo(() => {
    if (!gameData) return 0;
    return Math.max(0, ...gameData.products.currency.map((c) => c.ratePerRobux));
  }, [gameData]);

  const filteredArchive = useMemo(() => {
    if (!gameData) return [];
    const q = stockQuery.trim().toLowerCase();
    const list = gameData.limitedStock.archive;
    if (!q) return list;
    return list.filter((it) => {
      const name = it.slug ? catalog?.slugMap.get(it.slug)?.name ?? '' : '';
      return it.key.toLowerCase().includes(q) || name.toLowerCase().includes(q);
    });
  }, [gameData, catalog, stockQuery]);

  if (loading) {
    return (
      <main id="main" className="wrap compact-main" aria-busy="true">
        <div className="skeleton-line short" />
        <div className="skeleton-card" style={{ marginTop: 12 }}>
          <div className="skeleton-media" />
        </div>
      </main>
    );
  }

  if (!gameData) {
    return (
      <main id="main" className="wrap nf-main">
        <h1 className="nf-title">Data Panduan belum tersedia</h1>
        <p className="nf-desc">
          Jalankan dumper terbaru dan kompilasi ulang dengan <code>python main.py</code>.
        </p>
        <Link className="btn btn-primary" to="/">
          Kembali ke katalog
        </Link>
      </main>
    );
  }

  const jobMult = hasJobPass ? 1 + (gameData.jobs.gamepassBonus || 0.5) : 1;
  const pubMg = gameData.minigame.Reward?.PublicServer;
  const privMg = gameData.minigame.Reward?.PrivateServer;
  const sortedFuels = Object.entries(gameData.fuelPrices).sort((a, b) => a[1] - b[1]);
  const majorModPrices = Object.keys(PRICE_LABELS)
    .filter((k) => k in gameData.vehiclePrices)
    .map((k) => ({ key: k, label: PRICE_LABELS[k], price: gameData.vehiclePrices[k] }));

  return (
    <m.main
      id="main"
      className="wrap compact-main"
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.2, ease: EASE }}
    >
      {/* Compact Header + Section Tabs */}
      <div className="compact-bar">
        <div className="compact-bar-title">
          <h1 className="compact-h1">Panduan CDID</h1>
          <span className="muted-sm">Data ekonomi &amp; event langsung dari game</span>
        </div>
        <div className="pill-tabs compact-pills" role="tablist" aria-label="Kategori Panduan">
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'pack'}
            className={tab === 'pack' ? 'pill-tab is-active' : 'pill-tab'}
            onClick={() => setTab('pack')}
          >
            <Package className="ico-xs" aria-hidden="true" /> Car Pack &amp; Limited
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'jobs'}
            className={tab === 'jobs' ? 'pill-tab is-active' : 'pill-tab'}
            onClick={() => setTab('jobs')}
          >
            <Briefcase className="ico-xs" aria-hidden="true" /> Job &amp; Minigame
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'shop'}
            className={tab === 'shop' ? 'pill-tab is-active' : 'pill-tab'}
            onClick={() => setTab('shop')}
          >
            <ShoppingBag className="ico-xs" aria-hidden="true" /> Shop &amp; Gamepass
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'mods'}
            className={tab === 'mods' ? 'pill-tab is-active' : 'pill-tab'}
            onClick={() => setTab('mods')}
          >
            <Wrench className="ico-xs" aria-hidden="true" /> BBM &amp; Modif
          </button>
        </div>
      </div>

      {/* TAB 1: Car Pack & Limited Stock */}
      {tab === 'pack' && (
        <div className="guide-split">
          <div className="guide-card compact-panel">
            <div className="guide-card-head">
              <span className="guide-card-title-inline">
                <Package className="ico-sm" aria-hidden="true" /> Car Pack Aktif
              </span>
              {gameData.carPack && (
                <span className="countdown-pill">
                  <Clock className="ico-xs" aria-hidden="true" />
                  {formatCountdown(gameData.carPack.ends, nowMs)}
                </span>
              )}
            </div>
            <div className="guide-pad">
              {gameData.carPack ? (
                <>
                  <p className="muted-sm" style={{ marginBottom: 10 }}>
                    Harga: <strong>{formatNumber(gameData.carPack.priceBefore)} Robux</strong> ·
                    Diskon kepemilikan: {Math.round(gameData.carPack.ownedShare * 100)}%
                  </p>
                  <div className="sim-results-col">
                    {gameData.carPack.cars.map((pc) => {
                      const car = pc.slug ? catalog?.slugMap.get(pc.slug) : undefined;
                      const inner = (
                        <>
                          {car?.imgId ? (
                            <img
                              src={`/assets/${car.imgId}.webp`}
                              alt=""
                              className="box-item-thumb"
                            />
                          ) : (
                            <div className="box-item-thumb box-item-empty">
                              <Package className="ico-sm" aria-hidden="true" />
                            </div>
                          )}
                          <div className="box-item-meta">
                            <span className="box-item-name">{car?.name ?? pc.key}</span>
                            <span className="box-item-sub">
                              {car ? `${car.hp ?? '-'} HP · ${car.speed ?? '-'} km/h` : pc.key}
                            </span>
                          </div>
                        </>
                      );
                      return pc.slug ? (
                        <Link key={pc.key} to={`/car/${pc.slug}`} className="box-item is-link">
                          {inner}
                        </Link>
                      ) : (
                        <div key={pc.key} className="box-item">
                          {inner}
                        </div>
                      );
                    })}
                  </div>
                </>
              ) : (
                <p className="muted-sm">Tidak ada Car Pack aktif.</p>
              )}

              {gameData.limitedStock.new.length > 0 && (
                <div style={{ marginTop: 14 }}>
                  <p className="muted-sm" style={{ marginBottom: 8 }}>
                    <strong>NEW LIMITED STOCK ({gameData.limitedStock.new.length})</strong>
                  </p>
                  <div className="sim-results-col">
                    {gameData.limitedStock.new.map((entry) => {
                      const car = entry.slug ? catalog?.slugMap.get(entry.slug) : undefined;
                      const inner = (
                        <>
                          {car?.imgId ? (
                            <img
                              src={`/assets/${car.imgId}.webp`}
                              alt=""
                              className="box-item-thumb"
                            />
                          ) : (
                            <div className="box-item-thumb box-item-empty" />
                          )}
                          <div className="box-item-meta">
                            <span className="box-item-name">{car?.name ?? entry.key}</span>
                            <span className="box-item-sub">Stock: {entry.stock}</span>
                          </div>
                        </>
                      );
                      return entry.slug ? (
                        <Link key={entry.key} to={`/car/${entry.slug}`} className="box-item is-link">
                          {inner}
                        </Link>
                      ) : (
                        <div key={entry.key} className="box-item">
                          {inner}
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          </div>

          <div className="guide-card compact-panel">
            <div className="guide-card-head">
              <span className="guide-card-title-inline">
                Arsip Limited Stock ({filteredArchive.length})
              </span>
              <div className="search-wrap" style={{ maxWidth: 210 }}>
                <Search className="search-ico" strokeWidth={1.75} aria-hidden="true" />
                <input
                  type="search"
                  className="search-input"
                  placeholder="Cari limited..."
                  value={stockQuery}
                  onChange={(e) => setStockQuery(e.target.value)}
                />
              </div>
            </div>
            <div className="panel-scroll box-items-scroll">
              <div className="tier-grid compact-grid">
                {filteredArchive.map((entry) => {
                  const car = entry.slug ? catalog?.slugMap.get(entry.slug) : undefined;
                  const inner = (
                    <>
                      {car?.imgId ? (
                        <img
                          src={`/assets/${car.imgId}.webp`}
                          alt=""
                          className="box-item-thumb"
                          loading="lazy"
                        />
                      ) : (
                        <div className="box-item-thumb box-item-empty" />
                      )}
                      <div className="box-item-meta">
                        <span className="box-item-name">{car?.name ?? entry.key}</span>
                        <span className="box-item-sub">
                          {car ? formatRupiah(car.cost) : entry.key}
                        </span>
                      </div>
                    </>
                  );
                  return entry.slug ? (
                    <Link key={entry.key} to={`/car/${entry.slug}`} className="box-item is-link">
                      {inner}
                    </Link>
                  ) : (
                    <div key={entry.key} className="box-item">
                      {inner}
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: Jobs & Minigame */}
      {tab === 'jobs' && (
        <div className="guide-grid-2">
          <div className="guide-card">
            <div className="guide-card-head">
              <span className="guide-card-title-inline">
                <Briefcase className="ico-sm" aria-hidden="true" /> Gaji Pekerjaan
              </span>
              <label className="toggle-chip">
                <input
                  type="checkbox"
                  checked={hasJobPass}
                  onChange={(e) => setHasJobPass(e.target.checked)}
                />
                <span>+50% Pass</span>
              </label>
            </div>
            <table className="simple-table compact-table">
              <thead>
                <tr>
                  <th>Pekerjaan</th>
                  <th style={{ textAlign: 'right' }}>Gaji / Shift</th>
                </tr>
              </thead>
              <tbody>
                {gameData.jobs.list.map((job) => (
                  <tr key={job.key}>
                    <td>{job.name}</td>
                    <td style={{ textAlign: 'right' }}>
                      <strong>{formatRupiah(Math.round(job.salary * jobMult))}</strong>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="guide-card">
            <div className="guide-card-head">
              <span className="guide-card-title-inline">Reward Minigame</span>
            </div>
            <table className="simple-table compact-table">
              <thead>
                <tr>
                  <th>Hasil</th>
                  <th style={{ textAlign: 'right' }}>Public Server</th>
                  <th style={{ textAlign: 'right' }}>Private Server</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Menang</td>
                  <td style={{ textAlign: 'right' }}>
                    {formatRupiah(pubMg?.WIN_CASH_REWARD)} · {pubMg?.WIN_POINT_REWARD ?? 0} pt
                  </td>
                  <td style={{ textAlign: 'right' }}>
                    {formatRupiah(privMg?.WIN_CASH_REWARD)} · {privMg?.WIN_POINT_REWARD ?? 0} pt
                  </td>
                </tr>
                <tr>
                  <td>Seri</td>
                  <td style={{ textAlign: 'right' }}>
                    {formatRupiah(pubMg?.DRAW_CASH_REWARD)} · {pubMg?.DRAW_POINT_REWARD ?? 0} pt
                  </td>
                  <td style={{ textAlign: 'right' }}>
                    {formatRupiah(privMg?.DRAW_CASH_REWARD)} · {privMg?.DRAW_POINT_REWARD ?? 0} pt
                  </td>
                </tr>
                <tr>
                  <td>Kalah</td>
                  <td style={{ textAlign: 'right' }}>
                    {formatRupiah(pubMg?.LOSE_CASH_REWARD)} · {pubMg?.LOSE_POINT_REWARD ?? 0} pt
                  </td>
                  <td style={{ textAlign: 'right' }}>
                    {formatRupiah(privMg?.LOSE_CASH_REWARD)} · {privMg?.LOSE_POINT_REWARD ?? 0} pt
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 3: Shop & Gamepass */}
      {tab === 'shop' && (
        <div className="guide-split-rev">
          <div className="guide-card compact-panel">
            <div className="guide-card-head">
              <span className="guide-card-title-inline">
                <ShoppingBag className="ico-sm" aria-hidden="true" /> Gamepass ({gameData.products.gamepass.length})
              </span>
            </div>
            <div className="panel-scroll box-items-scroll">
              <div className="tier-grid compact-grid">
                {gameData.products.gamepass.map((gp) => (
                  <div key={gp.key} className="box-item">
                    {gp.imgId ? (
                      <img
                        src={`/assets/${gp.imgId}.webp`}
                        alt=""
                        className="box-item-thumb"
                        loading="lazy"
                      />
                    ) : (
                      <div className="box-item-thumb box-item-empty">
                        <ShoppingBag className="ico-sm" aria-hidden="true" />
                      </div>
                    )}
                    <div className="box-item-meta">
                      <span className="box-item-name">
                        {gp.name} · {formatNumber(gp.price)} R$
                      </span>
                      <span className="box-item-sub" title={gp.description}>
                        {gp.description}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="guide-card">
            <div className="guide-card-head">
              <span className="guide-card-title-inline">Cash Pack (Rp / Robux)</span>
            </div>
            <table className="simple-table compact-table">
              <thead>
                <tr>
                  <th>Paket</th>
                  <th style={{ textAlign: 'right' }}>Robux</th>
                  <th style={{ textAlign: 'right' }}>Rp / R$</th>
                </tr>
              </thead>
              <tbody>
                {gameData.products.currency.map((cur) => {
                  const isBest = cur.ratePerRobux === bestCurrencyRate && bestCurrencyRate > 0;
                  return (
                    <tr key={cur.key}>
                      <td>
                        {cur.name}{' '}
                        {isBest && <span className="badge-new badge-inline">BEST</span>}
                      </td>
                      <td style={{ textAlign: 'right' }}>{formatNumber(cur.price)} R$</td>
                      <td style={{ textAlign: 'right' }}>
                        <strong>{formatRupiah(cur.ratePerRobux)}</strong>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 4: Fuel & Mod Prices */}
      {tab === 'mods' && (
        <div className="guide-grid-2">
          <div className="guide-card">
            <div className="guide-card-head">
              <span className="guide-card-title-inline">
                <Fuel className="ico-sm" aria-hidden="true" /> Harga BBM
              </span>
            </div>
            <table className="simple-table compact-table">
              <thead>
                <tr>
                  <th>Jenis BBM</th>
                  <th style={{ textAlign: 'right' }}>Harga</th>
                </tr>
              </thead>
              <tbody>
                {sortedFuels.map(([name, price]) => (
                  <tr key={name}>
                    <td>{name}</td>
                    <td style={{ textAlign: 'right' }}>{formatRupiah(price)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="guide-card compact-panel">
            <div className="guide-card-head">
              <span className="guide-card-title-inline">
                <Wrench className="ico-sm" aria-hidden="true" /> Harga Modifikasi
              </span>
            </div>
            <div className="panel-scroll box-items-scroll">
              <table className="simple-table compact-table">
                <thead>
                  <tr>
                    <th>Item</th>
                    <th style={{ textAlign: 'right' }}>Harga</th>
                  </tr>
                </thead>
                <tbody>
                  {majorModPrices.map((mp) => (
                    <tr key={mp.key}>
                      <td>{mp.label}</td>
                      <td style={{ textAlign: 'right' }}>{formatRupiah(mp.price)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </m.main>
  );
}
