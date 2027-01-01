import {
  Briefcase,
  Car,
  Clock,
  EyeOff,
  Flame,
  Gift,
  Layers,
  Package,
  Search,
  ShoppingBag,
  Sparkles,
  Trash2,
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
  formatCountdown,
  formatNumber,
  formatRupiah,
  formatSpecValue,
  formatWibDateTime,
  isNewItem,
  isUpdatedItem,
} from '../lib/format';
import type {
  CarChange,
  CarSummary,
  CatalogData,
  EventAssetCategory,
  GameData,
} from '../types';

type LeakTab = 'pack' | 'assets' | 'economy' | 'removed';

const CATEGORY_LABELS: Record<EventAssetCategory | 'all', string> = {
  all: 'Semua',
  event: 'Event',
  rpTool: 'RP Tools',
  emote: 'Emote',
  npcVehicle: 'NPC Vehicle',
  plane: 'Plane',
  minigameMap: 'Minigame Map',
  sound: 'Sound',
};

function StatusBadges({
  added,
  updated,
  removed,
}: {
  added?: number;
  updated?: number;
  removed?: boolean;
}) {
  const isNew = isNewItem(added);
  const isUpd = isUpdatedItem(updated);
  if (!isNew && !isUpd && !removed) return null;
  return (
    <span className="leak-badges">
      {isNew && <span className="badge-new">Baru</span>}
      {isUpd && <span className="badge-updated">Diubah</span>}
      {removed && <span className="badge-removed">Dihapus</span>}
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
      {changes.length > 6 && (
        <span className="leak-more">+{changes.length - 6} perubahan lainnya</span>
      )}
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
          <span>{formatRupiah(car.cost)}</span>
        </div>
      </div>
    </Link>
  );
}

export function LeaksPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [catalog, setCatalog] = useState<CatalogData | null>(() => getCachedCatalog());
  const [gameData, setGameData] = useState<GameData | null>(() => getCachedGameData());
  const [loading, setLoading] = useState(() => !getCachedCatalog() || !getCachedGameData());

  const removedCars = gameData?.leaks?.removedCars ?? [];
  const tabParam = searchParams.get('tab');
  const activeTab: LeakTab =
    tabParam === 'assets' || tabParam === 'economy' || (tabParam === 'removed' && removedCars.length > 0)
      ? tabParam
      : 'pack';

  const [stockQuery, setStockQuery] = useState('');
  const [assetCat, setAssetCat] = useState<EventAssetCategory | 'all'>('all');
  const [assetOnlyRecent, setAssetOnlyRecent] = useState(false);
  const [assetQuery, setAssetQuery] = useState('');
  const [countdownText, setCountdownText] = useState('');

  useEffect(() => {
    document.title = 'Leak & Datamine | CDID Leak - LixLabs';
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

  const setTab = (tab: LeakTab) => {
    const next = new URLSearchParams(searchParams);
    if (tab === 'pack') next.delete('tab');
    else next.set('tab', tab);
    setSearchParams(next, { replace: true });
  };

  const filteredAssets = useMemo(() => {
    const list = gameData?.eventAssets ?? [];
    const q = assetQuery.trim().toLowerCase();
    return list.filter((it) => {
      if (assetCat !== 'all' && it.category !== assetCat) return false;
      if (assetOnlyRecent && !isNewItem(it.added) && !isUpdatedItem(it.updated)) return false;
      if (q && !`${it.name} ${it.detail} ${it.key}`.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [gameData, assetCat, assetOnlyRecent, assetQuery]);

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
      <main id="main" className="wrap compact-main">
        <div className="empty-state">
          <p className="empty-title">Data leak belum tersedia</p>
          <p className="empty-sub">Jalankan dumper Potassium dan compile ulang dengan main.py.</p>
        </div>
      </main>
    );
  }

  const placeVersion = gameData.meta.placeVersion ?? 0;
  const updatedMs = gameData.meta.dumpedAt ? gameData.meta.dumpedAt * 1000 : gameData.meta.updatedMs;
  const newCarCount = gameData.leaks?.newCars.length ?? 0;
  const updCarCount = gameData.leaks?.updatedCars.length ?? 0;
  const hiddenCount = gameData.leaks?.hiddenCars.length ?? 0;
  const boxChangeCount = (gameData.meta.newBoxCount ?? 0) + (gameData.meta.updatedBoxCount ?? 0);
  const rimChangeCount = (gameData.meta.newRimCount ?? 0) + (gameData.meta.updatedRimCount ?? 0);

  return (
    <main id="main" className="wrap compact-main leaks-page page-enter">
      <div className="compact-bar">
        <div className="compact-bar-title">
          <h1 className="compact-h1">Leak &amp; Datamine</h1>
          <span className="muted-sm">
            {placeVersion > 0 ? `v${placeVersion} · ` : ''}
            {formatWibDateTime(updatedMs, false)}
          </span>
        </div>

        <div className="pill-tabs" role="tablist" aria-label="Kategori leak">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'pack'}
            className={activeTab === 'pack' ? 'pill-tab is-active' : 'pill-tab'}
            onClick={() => setTab('pack')}
          >
            CarPack &amp; Stok
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'assets'}
            className={activeTab === 'assets' ? 'pill-tab is-active' : 'pill-tab'}
            onClick={() => setTab('assets')}
          >
            <span>Event &amp; Aset</span>
            <span className="pill-count">{formatNumber(gameData.eventAssets?.length ?? 0)}</span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'economy'}
            className={activeTab === 'economy' ? 'pill-tab is-active' : 'pill-tab'}
            onClick={() => setTab('economy')}
          >
            Produk &amp; Job
          </button>
          {removedCars.length > 0 && (
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'removed'}
              className={activeTab === 'removed' ? 'pill-tab is-active' : 'pill-tab'}
              onClick={() => setTab('removed')}
            >
              <span>Dihapus</span>
              <span className="pill-count">{formatNumber(removedCars.length)}</span>
            </button>
          )}
        </div>
      </div>

      <nav className="leak-shortcut-row" aria-label="Pintasan ke halaman utama">
        <Link to="/?status=2&sort=added:-1" className="leak-shortcut is-new">
          <Sparkles size={13} aria-hidden="true" />
          <span>Mobil Baru ({formatNumber(newCarCount)})</span>
        </Link>
        <Link to="/?status=3&sort=updated:-1" className="leak-shortcut is-upd">
          <Flame size={13} aria-hidden="true" />
          <span>Mobil Diubah ({formatNumber(updCarCount)})</span>
        </Link>
        <Link to="/?status=4" className="leak-shortcut">
          <EyeOff size={13} aria-hidden="true" />
          <span>Hidden ({formatNumber(hiddenCount)})</span>
        </Link>
        <Link to="/boxes" className="leak-shortcut">
          <Gift size={13} aria-hidden="true" />
          <span>Box</span>
          {boxChangeCount > 0 && <span className="badge-updated badge-xs">{boxChangeCount}</span>}
        </Link>
        <Link to="/rims" className="leak-shortcut">
          <Layers size={13} aria-hidden="true" />
          <span>Velg</span>
          {rimChangeCount > 0 && <span className="badge-updated badge-xs">{rimChangeCount}</span>}
        </Link>
      </nav>

      {activeTab === 'pack' && (
        <section className="leak-pack-split panel-enter">
          <div className="leak-pack-card">
            <div className="leak-pack-head">
              <div>
                <h2 className="leak-block-title">
                  <Package size={15} aria-hidden="true" />
                  CarPack Aktif
                  <StatusBadges added={carPack?.added} updated={carPack?.updated} />
                </h2>
                {carPack ? (
                  <p className="leak-row-sub">
                    ID #{carPack.productId ?? '-'} · Normal {formatNumber(carPack.priceBefore)} R$ · Share{' '}
                    {Math.round(carPack.ownedShare * 100)}%
                  </p>
                ) : (
                  <p className="leak-row-sub">Tidak ada CarPack aktif.</p>
                )}
              </div>
              {carPack && carPack.ends > 0 && (
                <div className="leak-countdown">
                  <Clock size={14} aria-hidden="true" />
                  <span>{countdownText}</span>
                </div>
              )}
            </div>
            {carPack && (
              <>
                <InlineChanges changes={carPack.changes} />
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
              </>
            )}
          </div>

          <div className="compact-panel leak-pane">
            <div className="leak-pane-head">
              <h2 className="leak-block-title">
                Limited Stock ({formatNumber(stockNew.length + stockArchive.length)})
              </h2>
              <label className="leak-search">
                <Search size={14} aria-hidden="true" />
                <input
                  className="ctl-input"
                  type="search"
                  placeholder="Cari stok..."
                  value={stockQuery}
                  onChange={(e) => setStockQuery(e.target.value)}
                />
              </label>
            </div>
            <div className="panel-scroll leak-scroll">
              {stockNew.length > 0 && (
                <div className="leak-subhead">New Limited ({formatNumber(stockNew.length)})</div>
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
                <div className="leak-subhead">Archive ({formatNumber(stockArchive.length)})</div>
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
          </div>
        </section>
      )}

      {activeTab === 'assets' && (
        <section className="compact-panel leak-pane panel-enter">
          <div className="leak-pane-head is-wrap">
            <label className="leak-search">
              <Search size={14} aria-hidden="true" />
              <input
                className="ctl-input"
                type="search"
                placeholder="Cari event, RP tool, emote, NPC..."
                value={assetQuery}
                onChange={(e) => setAssetQuery(e.target.value)}
              />
            </label>
            <div className="chip-row">
              {(Object.keys(CATEGORY_LABELS) as (EventAssetCategory | 'all')[]).map((cat) => (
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
            </div>
          </div>

          <div className="panel-scroll leak-scroll">
            {filteredAssets.length === 0 ? (
              <p className="muted-sm pad-sm">Tidak ada aset yang cocok.</p>
            ) : (
              <div className="leak-asset-grid">
                {filteredAssets.map((it) => (
                  <div key={`${it.category}:${it.key}`} className="leak-asset-item">
                    <div className="leak-asset-title">
                      <strong>{it.name}</strong>
                      <StatusBadges added={it.added} updated={it.updated} />
                    </div>
                    <span className="leak-row-sub">
                      {CATEGORY_LABELS[it.category]} · {it.detail}
                    </span>
                    <InlineChanges changes={it.changes} />
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      )}

      {activeTab === 'economy' && (
        <section className="leak-econ-split panel-enter">
          <div className="compact-panel leak-pane">
            <h2 className="leak-block-title">
              <ShoppingBag size={15} aria-hidden="true" />
              Gamepass ({formatNumber(gameData.products.gamepass.length)})
            </h2>
            <div className="panel-scroll leak-scroll">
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
            <div className="panel-scroll leak-scroll">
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
                          <th>Poin</th>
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

      {activeTab === 'removed' && removedCars.length > 0 && (
        <section className="compact-panel leak-pane panel-enter">
          <h2 className="leak-block-title">
            <Trash2 size={15} aria-hidden="true" />
            Mobil Dihapus ({formatNumber(removedCars.length)})
          </h2>
          <div className="panel-scroll leak-scroll">
            {removedCars.map((r) => (
              <div key={r.key} className="leak-row">
                <div>
                  <strong>{r.name}</strong>
                  <span className="leak-row-sub">
                    {r.key} · {r.dealer}
                  </span>
                </div>
                <div className="leak-diff-meta">
                  <span className="badge-removed">Dihapus</span>
                  <span className="tabular leak-time">
                    {formatWibDateTime(r.removedAt * 1000, false)}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </main>
  );
}
