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
    document.title = 'Panduan CDID | LixLabs';
    const timer = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    let active = true;
    const tasks: Promise<unknown>[] = [];
    if (!getCachedGameData()) {
      tasks.push(
        loadGameData().then((gd) => {
          if (active) setGameData(gd);
        }),
      );
    }
    if (!getCachedCatalog()) {
      tasks.push(
        loadCatalog().then((cat) => {
          if (active) setCatalog(cat);
        }),
      );
    }
    if (tasks.length === 0) {
      setLoading(false);
      return;
    }
    void Promise.all(tasks).finally(() => {
      if (active) setLoading(false);
    });
    return () => {
      active = false;
    };
  }, []);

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
        <div className="skeleton-card mt-sm">
          <div className="skeleton-media" />
        </div>
      </main>
    );
  }

  if (!gameData) {
    return (
      <main id="main" className="wrap nf-main page-enter">
        <h1 className="nf-title">Data panduan belum tersedia</h1>
        <p className="nf-desc">Coba lagi nanti atau kembali ke katalog.</p>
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
    <main id="main" className="wrap compact-main page-enter">
      <div className="compact-bar">
        <div className="compact-bar-title">
          <h1 className="compact-h1">Panduan</h1>
          <span className="muted-sm">Car pack, job, gamepass, dan harga modif.</span>
        </div>
        <div className="pill-tabs" role="tablist" aria-label="Kategori Panduan">
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'pack'}
            className={tab === 'pack' ? 'pill-tab is-active' : 'pill-tab'}
            onClick={() => setTab('pack')}
          >
            <Package className="ico-xs" aria-hidden="true" /> Car Pack
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'jobs'}
            className={tab === 'jobs' ? 'pill-tab is-active' : 'pill-tab'}
            onClick={() => setTab('jobs')}
          >
            <Briefcase className="ico-xs" aria-hidden="true" /> Job
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'shop'}
            className={tab === 'shop' ? 'pill-tab is-active' : 'pill-tab'}
            onClick={() => setTab('shop')}
          >
            <ShoppingBag className="ico-xs" aria-hidden="true" /> Shop
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'mods'}
            className={tab === 'mods' ? 'pill-tab is-active' : 'pill-tab'}
            onClick={() => setTab('mods')}
          >
            <Wrench className="ico-xs" aria-hidden="true" /> BBM &amp; Mod
          </button>
        </div>
      </div>

      {tab === 'pack' && (
        <div className="guide-split panel-enter" key="pack">
          <div className="guide-card compact-panel">
            <div className="guide-card-head">
              <span className="guide-card-title-inline">
                <Package className="ico-sm" aria-hidden="true" /> Car Pack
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
                  <p className="muted-sm mb-sm">
                    Harga: <strong>{formatNumber(gameData.carPack.priceBefore)} Robux</strong> ·
                    Diskon: {Math.round(gameData.carPack.ownedShare * 100)}%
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
                              {car ? `${car.hp ?? '-'} HP · ${car.speed ?? '-'} km/h` : '-'}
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
                <div className="mt-md">
                  <p className="muted-sm mb-sm">
                    <strong>Limited Baru ({gameData.limitedStock.new.length})</strong>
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
                            <span className="box-item-sub">Stok: {entry.stock}</span>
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
                Arsip Limited ({filteredArchive.length})
              </span>
              <div className="search-wrap search-compact">
                <Search className="search-ico" strokeWidth={1.75} aria-hidden="true" />
                <input
                  type="search"
                  className="search-input search-input-plain"
                  placeholder="Cari limited..."
                  value={stockQuery}
                  onChange={(e) => setStockQuery(e.target.value)}
                />
              </div>
            </div>
            <div className="panel-scroll box-items-scroll">
              <div className="tier-grid">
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
                          {car ? formatRupiah(car.cost) : '-'}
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

      {tab === 'jobs' && (
        <div className="guide-grid-2 panel-enter" key="jobs">
          <div className="guide-card">
            <div className="guide-card-head">
              <span className="guide-card-title-inline">
                <Briefcase className="ico-sm" aria-hidden="true" /> Gaji Job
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
            <table className="simple-table">
              <thead>
                <tr>
                  <th>Pekerjaan</th>
                  <th className="ta-right">Gaji / Shift</th>
                </tr>
              </thead>
              <tbody>
                {gameData.jobs.list.map((job) => (
                  <tr key={job.key}>
                    <td>{job.name}</td>
                    <td className="ta-right">
                      <strong>{formatRupiah(Math.round(job.salary * jobMult))}</strong>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="guide-card">
            <div className="guide-card-head">
              <span className="guide-card-title-inline">Minigame</span>
            </div>
            <table className="simple-table">
              <thead>
                <tr>
                  <th>Hasil</th>
                  <th className="ta-right">Public</th>
                  <th className="ta-right">Private</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Menang</td>
                  <td className="ta-right">
                    {formatRupiah(pubMg?.WIN_CASH_REWARD)} · {pubMg?.WIN_POINT_REWARD ?? 0} pt
                  </td>
                  <td className="ta-right">
                    {formatRupiah(privMg?.WIN_CASH_REWARD)} · {privMg?.WIN_POINT_REWARD ?? 0} pt
                  </td>
                </tr>
                <tr>
                  <td>Seri</td>
                  <td className="ta-right">
                    {formatRupiah(pubMg?.DRAW_CASH_REWARD)} · {pubMg?.DRAW_POINT_REWARD ?? 0} pt
                  </td>
                  <td className="ta-right">
                    {formatRupiah(privMg?.DRAW_CASH_REWARD)} · {privMg?.DRAW_POINT_REWARD ?? 0} pt
                  </td>
                </tr>
                <tr>
                  <td>Kalah</td>
                  <td className="ta-right">
                    {formatRupiah(pubMg?.LOSE_CASH_REWARD)} · {pubMg?.LOSE_POINT_REWARD ?? 0} pt
                  </td>
                  <td className="ta-right">
                    {formatRupiah(privMg?.LOSE_CASH_REWARD)} · {privMg?.LOSE_POINT_REWARD ?? 0} pt
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'shop' && (
        <div className="guide-split-rev panel-enter" key="shop">
          <div className="guide-card compact-panel">
            <div className="guide-card-head">
              <span className="guide-card-title-inline">
                <ShoppingBag className="ico-sm" aria-hidden="true" /> Gamepass ({gameData.products.gamepass.length})
              </span>
            </div>
            <div className="panel-scroll box-items-scroll">
              <div className="tier-grid">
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
              <span className="guide-card-title-inline">Cash Pack</span>
            </div>
            <table className="simple-table">
              <thead>
                <tr>
                  <th>Paket</th>
                  <th className="ta-right">Robux</th>
                  <th className="ta-right">Rp / R$</th>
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
                      <td className="ta-right">{formatNumber(cur.price)} R$</td>
                      <td className="ta-right">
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

      {tab === 'mods' && (
        <div className="guide-grid-2 panel-enter" key="mods">
          <div className="guide-card">
            <div className="guide-card-head">
              <span className="guide-card-title-inline">
                <Fuel className="ico-sm" aria-hidden="true" /> Harga BBM
              </span>
            </div>
            <table className="simple-table">
              <thead>
                <tr>
                  <th>Jenis</th>
                  <th className="ta-right">Harga</th>
                </tr>
              </thead>
              <tbody>
                {sortedFuels.map(([name, price]) => (
                  <tr key={name}>
                    <td>{name}</td>
                    <td className="ta-right">{formatRupiah(price)}</td>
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
              <table className="simple-table">
                <thead>
                  <tr>
                    <th>Item</th>
                    <th className="ta-right">Harga</th>
                  </tr>
                </thead>
                <tbody>
                  {majorModPrices.map((mp) => (
                    <tr key={mp.key}>
                      <td>{mp.label}</td>
                      <td className="ta-right">{formatRupiah(mp.price)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
