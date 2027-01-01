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
  isNewBox,
  isNewCar,
  isNewItem,
  isUpdatedBox,
  isUpdatedCar,
  isUpdatedItem,
} from '../lib/format';
import type {
  CarChange,
  CarSummary,
  CatalogData,
  EventAssetCategory,
  GameData,
} from '../types';

type LeakTab = 'diff' | 'pack' | 'hidden' | 'assets' | 'economy';
type HiddenFilter = 'all' | 'recent' | 'nodealer' | 'limitedlist';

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
      {isUpd && <span className="badge-upd">Diubah</span>}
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

function MiniCarCard({
  car,
  badge,
}: {
  car: CarSummary;
  badge?: 'new' | 'upd';
}) {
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
            width={160}
            height={112}
            loading="lazy"
            decoding="async"
          />
        ) : (
          <Car size={20} strokeWidth={1.5} aria-hidden="true" />
        )}
        {(badge === 'new' || isNewCar(car.added)) && (
          <span className="badge-new leak-thumb-badge">Baru</span>
        )}
        {badge !== 'new' && (badge === 'upd' || isUpdatedCar(car.updated)) && (
          <span className="badge-upd leak-thumb-badge">Diubah</span>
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

  const tabParam = searchParams.get('tab');
  const activeTab: LeakTab =
    tabParam === 'pack' ||
    tabParam === 'hidden' ||
    tabParam === 'assets' ||
    tabParam === 'economy'
      ? tabParam
      : 'diff';

  const [stockQuery, setStockQuery] = useState('');
  const [hiddenQuery, setHiddenQuery] = useState('');
  const [hiddenFilter, setHiddenFilter] = useState<HiddenFilter>('all');
  const [hiddenLimit, setHiddenLimit] = useState(48);
  const [assetCat, setAssetCat] = useState<EventAssetCategory | 'all'>('all');
  const [assetOnlyRecent, setAssetOnlyRecent] = useState(false);
  const [assetQuery, setAssetQuery] = useState('');
  const [countdownText, setCountdownText] = useState('');

  useEffect(() => {
    document.title = 'Leak & Update | CDID Leak - LixLabs';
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
    if (tab === 'diff') next.delete('tab');
    else next.set('tab', tab);
    setSearchParams(next, { replace: true });
  };

  const newCarList = useMemo(() => {
    if (!catalog || !gameData?.leaks) return [];
    return gameData.leaks.newCars
      .map((s) => catalog.slugMap.get(s))
      .filter((c): c is CarSummary => Boolean(c));
  }, [catalog, gameData]);

  const updatedCarList = useMemo(() => {
    if (!catalog || !gameData?.leaks) return [];
    return gameData.leaks.updatedCars
      .map((u) => {
        const car = catalog.slugMap.get(u.slug);
        return car ? { car, updated: u.updated, changes: u.changes } : null;
      })
      .filter((x): x is { car: CarSummary; updated: number; changes: CarChange[] } => Boolean(x));
  }, [catalog, gameData]);

  const removedCars = gameData?.leaks?.removedCars ?? [];

  const changedBoxes = useMemo(() => {
    return (gameData?.gacha.boxes ?? []).filter((b) => isNewBox(b.added) || isUpdatedBox(b.updated));
  }, [gameData]);

  const changedRims = useMemo(() => {
    return (gameData?.rims ?? []).filter((r) => isNewItem(r.added) || isUpdatedItem(r.updated));
  }, [gameData]);

  const hiddenCarsAll = useMemo(() => {
    if (!catalog) return [];
    const slugs = gameData?.leaks?.hiddenCars;
    if (slugs && slugs.length > 0) {
      return slugs
        .map((s) => catalog.slugMap.get(s))
        .filter((c): c is CarSummary => Boolean(c));
    }
    return catalog.cars.filter((c) => c.unob || c.dealer === '-' || c.inLimitedList);
  }, [catalog, gameData]);

  const hiddenCarsFiltered = useMemo(() => {
    const q = hiddenQuery.trim().toLowerCase();
    return hiddenCarsAll.filter((car) => {
      if (q && !car.find.includes(q)) return false;
      if (hiddenFilter === 'recent' && !isNewCar(car.added) && !isUpdatedCar(car.updated)) return false;
      if (hiddenFilter === 'nodealer' && car.dealer !== '-') return false;
      if (hiddenFilter === 'limitedlist' && !car.inLimitedList) return false;
      return true;
    });
  }, [hiddenCarsAll, hiddenQuery, hiddenFilter]);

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

  const totalNew =
    newCarList.length +
    (gameData?.meta.newBoxCount ?? 0) +
    (gameData?.meta.newRimCount ?? 0) +
    (gameData?.meta.newAssetCount ?? 0) +
    (gameData?.meta.newProductCount ?? 0) +
    (gameData?.meta.newJobCount ?? 0);

  const totalUpdated =
    updatedCarList.length +
    (gameData?.meta.updatedBoxCount ?? 0) +
    (gameData?.meta.updatedRimCount ?? 0) +
    (gameData?.meta.updatedAssetCount ?? 0) +
    (gameData?.meta.updatedProductCount ?? 0) +
    (gameData?.meta.updatedJobCount ?? 0);

  const hasAnyDiff =
    newCarList.length > 0 ||
    updatedCarList.length > 0 ||
    removedCars.length > 0 ||
    changedBoxes.length > 0 ||
    changedRims.length > 0;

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

  return (
    <main id="main" className="wrap compact-main leaks-page">
      <header className="page-head leak-head">
        <div>
          <h1 className="page-title">Leak & Update</h1>
          <p className="page-sub">
            {placeVersion > 0 ? `PlaceVersion v${placeVersion} · ` : ''}
            Update {formatWibDateTime(updatedMs, false)}
          </p>
        </div>
        <div className="leak-stat-chips">
          <span className="leak-chip is-new">
            <Sparkles size={13} aria-hidden="true" />
            {formatNumber(totalNew)} Baru
          </span>
          <span className="leak-chip is-upd">
            <Flame size={13} aria-hidden="true" />
            {formatNumber(totalUpdated)} Diubah
          </span>
          <span className="leak-chip is-rem">
            <Trash2 size={13} aria-hidden="true" />
            {formatNumber(removedCars.length)} Dihapus
          </span>
        </div>
      </header>

      <div className="spec-tabs leak-tabs" role="tablist" aria-label="Kategori leak">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'diff'}
          className="spec-tab"
          onClick={() => setTab('diff')}
        >
          Perubahan
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'pack'}
          className="spec-tab"
          onClick={() => setTab('pack')}
        >
          CarPack & Stok
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'hidden'}
          className="spec-tab"
          onClick={() => setTab('hidden')}
        >
          Hidden ({formatNumber(hiddenCarsAll.length)})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'assets'}
          className="spec-tab"
          onClick={() => setTab('assets')}
        >
          Event & Aset ({formatNumber(gameData.eventAssets?.length ?? 0)})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'economy'}
          className="spec-tab"
          onClick={() => setTab('economy')}
        >
          Produk & Job
        </button>
      </div>

      {activeTab === 'diff' && (
        <section className="leak-section panel-enter">
          {!hasAnyDiff && (
            <div className="empty-state">
              <p className="empty-title">Baseline data baru saja disimpan</p>
              <p className="empty-sub">
                Belum ada perubahan dalam 7 hari terakhir. Setiap dump berikutnya akan otomatis
                menandai mobil, box, velg, produk, job, dan aset yang baru masuk, diubah, atau dihapus di sini.
              </p>
            </div>
          )}

          {newCarList.length > 0 && (
            <div className="leak-block">
              <h2 className="leak-block-title">
                <Sparkles size={15} aria-hidden="true" />
                Mobil Baru ({formatNumber(newCarList.length)})
              </h2>
              <div className="leak-car-grid">
                {newCarList.map((car) => (
                  <MiniCarCard key={car.slug} car={car} badge="new" />
                ))}
              </div>
            </div>
          )}

          {updatedCarList.length > 0 && (
            <div className="leak-block">
              <h2 className="leak-block-title">
                <Flame size={15} aria-hidden="true" />
                Mobil Diubah ({formatNumber(updatedCarList.length)})
              </h2>
              <div className="leak-diff-cards">
                {updatedCarList.map(({ car, updated, changes }) => (
                  <article key={car.slug} className="leak-diff-card">
                    <div className="leak-diff-head">
                      <Link
                        to={`/car/${car.slug}`}
                        className="leak-diff-title"
                        onMouseEnter={() => prefetchCarDetail(car.slug)}
                      >
                        {car.name}
                      </Link>
                      <div className="leak-diff-meta">
                        <span className="badge-upd">Diubah</span>
                        <span className="tabular leak-time">
                          {formatWibDateTime(updated * 1000, false)}
                        </span>
                      </div>
                    </div>
                    <InlineChanges changes={changes} />
                  </article>
                ))}
              </div>
            </div>
          )}

          {removedCars.length > 0 && (
            <div className="leak-block">
              <h2 className="leak-block-title">
                <Trash2 size={15} aria-hidden="true" />
                Mobil Dihapus ({formatNumber(removedCars.length)})
              </h2>
              <div className="leak-list">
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
            </div>
          )}

          {changedBoxes.length > 0 && (
            <div className="leak-block">
              <h2 className="leak-block-title">
                <Gift size={15} aria-hidden="true" />
                Box Baru / Diubah ({formatNumber(changedBoxes.length)})
              </h2>
              <div className="chip-row">
                {changedBoxes.map((b) => (
                  <Link key={b.id} to={`/boxes?box=${b.id}`} className="meta-chip is-link">
                    {BOX_LABELS[b.id] ?? b.id}
                    <StatusBadges added={b.added} updated={b.updated} />
                  </Link>
                ))}
              </div>
            </div>
          )}

          {changedRims.length > 0 && (
            <div className="leak-block">
              <h2 className="leak-block-title">
                <Layers size={15} aria-hidden="true" />
                Velg Baru / Diubah ({formatNumber(changedRims.length)})
              </h2>
              <div className="chip-row">
                {changedRims.slice(0, 40).map((r) => (
                  <Link
                    key={r.name}
                    to={r.assetId ? `/rims?id=${r.assetId}` : '/rims'}
                    className="meta-chip is-link"
                  >
                    {r.name}
                    <StatusBadges added={r.added} updated={r.updated} />
                  </Link>
                ))}
              </div>
            </div>
          )}
        </section>
      )}

      {activeTab === 'pack' && (
        <section className="leak-section panel-enter">
          {carPack && (
            <div className="leak-pack-card">
              <div className="leak-pack-head">
                <div>
                  <h2 className="leak-block-title">
                    <Package size={16} aria-hidden="true" />
                    CarPack Aktif
                    <StatusBadges added={carPack.added} updated={carPack.updated} />
                  </h2>
                  <p className="leak-row-sub">
                    Product ID #{carPack.productId ?? '-'} · Harga Normal{' '}
                    {formatNumber(carPack.priceBefore)} Robux · Owned Share{' '}
                    {Math.round(carPack.ownedShare * 100)}%
                  </p>
                </div>
                {carPack.ends > 0 && (
                  <div className="leak-countdown">
                    <Clock size={14} aria-hidden="true" />
                    <span>{countdownText}</span>
                  </div>
                )}
              </div>
              <InlineChanges changes={carPack.changes} />
              <div className="leak-car-grid mt-sm">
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

          <div className="leak-toolbar">
            <label className="leak-search">
              <Search size={15} aria-hidden="true" />
              <input
                className="ctl-input"
                type="search"
                placeholder="Cari mobil limited stock..."
                value={stockQuery}
                onChange={(e) => setStockQuery(e.target.value)}
              />
            </label>
          </div>

          <div className="leak-block">
            <h2 className="leak-block-title">
              New Limited Stock ({formatNumber(stockNew.length)})
            </h2>
            <div className="leak-list">
              {stockNew.length === 0 ? (
                <p className="leak-row-sub">Tidak ada entri cocok.</p>
              ) : (
                stockNew.map((s) => (
                  <div key={s.key} className="leak-row">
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
                    <span className="leak-stock-pill tabular">
                      Stok: {formatNumber(s.stock)}
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="leak-block">
            <h2 className="leak-block-title">
              Archive Limited Stock ({formatNumber(stockArchive.length)})
            </h2>
            <div className="leak-list">
              {stockArchive.length === 0 ? (
                <p className="leak-row-sub">Tidak ada entri cocok.</p>
              ) : (
                stockArchive.map((s) => (
                  <div key={s.key} className="leak-row">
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
                    <span className="leak-stock-pill tabular">
                      Stok: {formatNumber(s.stock)}
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>
        </section>
      )}

      {activeTab === 'hidden' && (
        <section className="leak-section panel-enter">
          <div className="leak-toolbar">
            <label className="leak-search">
              <Search size={15} aria-hidden="true" />
              <input
                className="ctl-input"
                type="search"
                placeholder="Cari mobil hidden / unob..."
                value={hiddenQuery}
                onChange={(e) => {
                  setHiddenQuery(e.target.value);
                  setHiddenLimit(48);
                }}
              />
            </label>
            <div className="chip-row">
              {(
                [
                  ['all', 'Semua'],
                  ['recent', 'Baru / Diubah'],
                  ['nodealer', 'Tanpa Dealer'],
                  ['limitedlist', 'LimitedList'],
                ] as const
              ).map(([val, lbl]) => (
                <button
                  key={val}
                  type="button"
                  className={hiddenFilter === val ? 'meta-chip is-accent is-btn' : 'meta-chip is-btn'}
                  onClick={() => {
                    setHiddenFilter(val);
                    setHiddenLimit(48);
                  }}
                >
                  {lbl}
                </button>
              ))}
            </div>
          </div>

          <p className="leak-row-sub">
            <EyeOff size={13} className="ico-inline" aria-hidden="true" /> Menampilkan{' '}
            {formatNumber(Math.min(hiddenLimit, hiddenCarsFiltered.length))} dari{' '}
            {formatNumber(hiddenCarsFiltered.length)} mobil.
          </p>

          <div className="leak-car-grid">
            {hiddenCarsFiltered.slice(0, hiddenLimit).map((car) => (
              <MiniCarCard key={car.slug} car={car} />
            ))}
          </div>

          {hiddenCarsFiltered.length > hiddenLimit && (
            <div className="leak-more-wrap">
              <button
                type="button"
                className="btn btn-quiet"
                onClick={() => setHiddenLimit((n) => n + 48)}
              >
                Tampilkan lebih banyak ({formatNumber(hiddenCarsFiltered.length - hiddenLimit)} tersisa)
              </button>
            </div>
          )}
        </section>
      )}

      {activeTab === 'assets' && (
        <section className="leak-section panel-enter">
          <div className="leak-toolbar">
            <label className="leak-search">
              <Search size={15} aria-hidden="true" />
              <input
                className="ctl-input"
                type="search"
                placeholder="Cari aset event, RP tool, emote, NPC..."
                value={assetQuery}
                onChange={(e) => setAssetQuery(e.target.value)}
              />
            </label>
            <label className="toggle-chip">
              <input
                type="checkbox"
                checked={assetOnlyRecent}
                onChange={(e) => setAssetOnlyRecent(e.target.checked)}
              />
              <span>Hanya Baru / Diubah</span>
            </label>
          </div>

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
          </div>

          <div className="leak-list">
            {filteredAssets.length === 0 ? (
              <div className="empty-state">
                <p className="empty-title">Tidak ada aset yang cocok</p>
              </div>
            ) : (
              filteredAssets.map((it) => (
                <div key={`${it.category}:${it.key}`} className="leak-row">
                  <div>
                    <strong>{it.name}</strong>
                    <span className="leak-row-sub">
                      {CATEGORY_LABELS[it.category]} · {it.detail}
                    </span>
                    <StatusBadges added={it.added} updated={it.updated} />
                    <InlineChanges changes={it.changes} />
                  </div>
                </div>
              ))
            )}
          </div>
        </section>
      )}

      {activeTab === 'economy' && (
        <section className="leak-section panel-enter">
          <div className="leak-block">
            <h2 className="leak-block-title">
              <ShoppingBag size={15} aria-hidden="true" />
              Gamepass ({formatNumber(gameData.products.gamepass.length)})
            </h2>
            <div className="leak-gp-grid">
              {gameData.products.gamepass.map((gp) => (
                <article key={gp.key} className="leak-gp-card">
                  <div className="leak-gp-thumb">
                    {gp.imgId ? (
                      <img
                        src={`/assets/${gp.imgId}.webp`}
                        alt={gp.name}
                        width={64}
                        height={64}
                        loading="lazy"
                        decoding="async"
                      />
                    ) : (
                      <ShoppingBag size={20} aria-hidden="true" />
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

          <div className="leak-block">
            <h2 className="leak-block-title">Produk Box & Currency</h2>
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
                      <td>
                        <StatusBadges added={bx.added} updated={bx.updated} />
                      </td>
                    </tr>
                  ))}
                  {gameData.products.currency.map((cur) => (
                    <tr key={`cur:${cur.key}`}>
                      <td>Cash</td>
                      <td>{cur.name}</td>
                      <td className="tabular">{formatNumber(cur.price)} R$</td>
                      <td className="tabular">{formatRupiah(cur.ratePerRobux)}/R$</td>
                      <td>
                        <StatusBadges added={cur.added} updated={cur.updated} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="leak-block">
            <h2 className="leak-block-title">
              <Briefcase size={15} aria-hidden="true" />
              Daftar Job (Multiplier {gameData.jobs.multiplier}x · GP +{Math.round(gameData.jobs.gamepassBonus * 100)}%)
            </h2>
            <div className="leak-table-wrap">
              <table className="leak-table">
                <thead>
                  <tr>
                    <th>Key</th>
                    <th>Nama</th>
                    <th>Gaji Dasar</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {gameData.jobs.list.map((j) => (
                    <tr key={j.key}>
                      <td>{j.key}</td>
                      <td>{j.name}</td>
                      <td className="tabular">{formatRupiah(j.salary)}</td>
                      <td>
                        <StatusBadges added={j.added} updated={j.updated} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {gameData.minigame?.Reward && (
            <div className="leak-block">
              <h2 className="leak-block-title">
                Minigame Rewards
                <StatusBadges added={gameData.minigame.added} updated={gameData.minigame.updated} />
              </h2>
              <InlineChanges changes={gameData.minigame.changes} />
              <div className="leak-table-wrap">
                <table className="leak-table">
                  <thead>
                    <tr>
                      <th>Server</th>
                      <th>Win Cash</th>
                      <th>Draw Cash</th>
                      <th>Lose Cash</th>
                      <th>Win/Draw/Lose Poin</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(['PublicServer', 'PrivateServer'] as const).map((tierKey) => {
                      const t = gameData.minigame.Reward?.[tierKey];
                      if (!t) return null;
                      return (
                        <tr key={tierKey}>
                          <td>{tierKey === 'PublicServer' ? 'Public Server' : 'Private Server'}</td>
                          <td className="tabular">{formatRupiah(t.WIN_CASH_REWARD)}</td>
                          <td className="tabular">{formatRupiah(t.DRAW_CASH_REWARD)}</td>
                          <td className="tabular">{formatRupiah(t.LOSE_CASH_REWARD)}</td>
                          <td className="tabular">
                            {t.WIN_POINT_REWARD ?? 0} / {t.DRAW_POINT_REWARD ?? 0} / {t.LOSE_POINT_REWARD ?? 0}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </section>
      )}
    </main>
  );
}
