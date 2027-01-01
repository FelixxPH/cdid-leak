import { Gift, Search } from 'lucide-react';
import { type CSSProperties, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { getCachedGameData, loadGameData } from '../lib/catalog';
import { formatNumber, formatRupiah, isNewBox, isUpdatedBox } from '../lib/format';
import type { GachaItem, GameData } from '../types';

const BOX_LABELS: Record<string, string> = {
  MinigameBox: 'Minigame',
  RaidBox: 'Raid',
  LimitedBox: 'Limited',
  RobuxBox: 'Robux',
  GamepassBox: 'Gamepass',
  LegendaryBox: 'Legendary',
  EpicBox: 'Epic',
  RareBox: 'Rare',
  CommonBox: 'Common',
};

type AllTypeFilter = 'all' | 'car' | 'other';

function formatPct(fraction: number): string {
  const pct = fraction * 100;
  if (pct <= 0) return '0%';
  if (pct < 0.01) return `${pct.toFixed(4)}%`;
  if (pct < 0.1) return `${pct.toFixed(3)}%`;
  if (pct < 1) return `${pct.toFixed(2)}%`;
  return `${pct % 1 === 0 ? pct.toFixed(0) : pct.toFixed(2)}%`;
}

function getBoxPriceInfo(boxId: string, game: GameData): string {
  const meta = game.gacha.meta;
  if (boxId === 'MinigameBox') {
    return `${formatNumber(Number(meta.MinigameBoxPrice ?? 20))} Poin`;
  }
  if (boxId === 'CommonBox') {
    return formatRupiah(Number(meta.CommonBoxPrice ?? 100000000));
  }
  if (boxId === 'RobuxBox' || boxId === 'LimitedBox') {
    const prod = game.products.box[0];
    return `${formatNumber(prod?.price ?? Number(meta.Crates ?? 45))} Robux`;
  }
  if (boxId === 'RaidBox') return 'Reward Raid';
  if (boxId === 'GamepassBox') return 'Event';
  return 'Drop / Event';
}

export function BoxesPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [gameData, setGameData] = useState<GameData | null>(() => getCachedGameData());
  const [loading, setLoading] = useState(() => !getCachedGameData());
  const [itemQuery, setItemQuery] = useState(() => searchParams.get('q') ?? '');
  const [selectedTierIdx, setSelectedTierIdx] = useState<number>(() => {
    const raw = searchParams.get('tier');
    if (raw === null || raw === '') return -1;
    const n = Number.parseInt(raw, 10);
    return Number.isFinite(n) && n >= 0 ? n : -1;
  });
  const [carsOnly, setCarsOnly] = useState(() => searchParams.get('cars') === '1');
  const [allTypeFilter, setAllTypeFilter] = useState<AllTypeFilter>(() => {
    const t = searchParams.get('type');
    if (t === 'car' || t === 'other') return t;
    return 'all';
  });

  useEffect(() => {
    document.title = 'Box & Gacha | CDID Leak - LixLabs';
    if (getCachedGameData()) return;
    let active = true;
    setLoading(true);
    loadGameData()
      .then((data) => {
        if (active) setGameData(data);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const boxes = gameData?.gacha.boxes ?? [];
  const requestedBox = (searchParams.get('box') ?? 'all').toLowerCase();
  const isAllMode = requestedBox === 'all' || requestedBox === '';
  const activeBox = useMemo(() => {
    if (isAllMode || boxes.length === 0) return null;
    return boxes.find((b) => b.id.toLowerCase() === requestedBox) ?? null;
  }, [boxes, requestedBox, isAllMode]);

  const effectiveAllMode = isAllMode || !activeBox;

  const allItemsCount = useMemo(
    () => boxes.reduce((acc, b) => acc + b.totalItems, 0),
    [boxes],
  );

  useEffect(() => {
    const next = new URLSearchParams(searchParams);
    if (!effectiveAllMode && selectedTierIdx >= 0) next.set('tier', String(selectedTierIdx));
    else next.delete('tier');
    if (!effectiveAllMode && carsOnly) next.set('cars', '1');
    else next.delete('cars');
    if (effectiveAllMode && allTypeFilter !== 'all') next.set('type', allTypeFilter);
    else next.delete('type');
    const q = itemQuery.trim();
    if (q) next.set('q', q);
    else next.delete('q');
    if (next.toString() !== searchParams.toString()) {
      setSearchParams(next, { replace: true });
    }
  }, [effectiveAllMode, selectedTierIdx, carsOnly, allTypeFilter, itemQuery, searchParams, setSearchParams]);

  const selectBox = (boxId: string) => {
    setItemQuery('');
    setSelectedTierIdx(-1);
    setCarsOnly(false);
    setAllTypeFilter('all');
    const next = new URLSearchParams(searchParams);
    if (boxId === 'all') next.set('box', 'all');
    else next.set('box', boxId);
    next.delete('tier');
    next.delete('cars');
    next.delete('type');
    next.delete('q');
    setSearchParams(next, { replace: true });
  };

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

  if (!gameData || boxes.length === 0) {
    return (
      <main id="main" className="wrap nf-main page-enter">
        <h1 className="nf-title">Data box belum tersedia</h1>
        <p className="nf-desc">Coba lagi nanti atau kembali ke daftar mobil.</p>
        <Link className="btn btn-primary" to="/">
          Kembali ke mobil
        </Link>
      </main>
    );
  }

  const qNorm = itemQuery.trim().toLowerCase();

  const displayedItems: {
    boxLabel?: string;
    item: GachaItem;
    tierName: string;
    tierColor: string;
  }[] = (() => {
    const pool: {
      boxLabel?: string;
      item: GachaItem;
      tierName: string;
      tierColor: string;
    }[] = [];

    if (effectiveAllMode) {
      for (const b of boxes) {
        const bLbl = BOX_LABELS[b.id] ?? b.id;
        for (const t of b.tiers) {
          for (const it of t.items) {
            if (allTypeFilter === 'car' && it.type !== 'Car') continue;
            if (allTypeFilter === 'other' && it.type === 'Car') continue;
            if (
              qNorm &&
              !it.displayName.toLowerCase().includes(qNorm) &&
              !it.name.toLowerCase().includes(qNorm) &&
              !it.type.toLowerCase().includes(qNorm) &&
              !bLbl.toLowerCase().includes(qNorm)
            ) {
              continue;
            }
            pool.push({ boxLabel: bLbl, item: it, tierName: t.name, tierColor: t.color });
          }
        }
      }
      return pool;
    }

    const tiersToScan =
      selectedTierIdx >= 0 && activeBox.tiers[selectedTierIdx]
        ? [activeBox.tiers[selectedTierIdx]]
        : activeBox.tiers;

    for (const t of tiersToScan) {
      for (const it of t.items) {
        if (carsOnly && it.type !== 'Car') continue;
        if (
          qNorm &&
          !it.displayName.toLowerCase().includes(qNorm) &&
          !it.name.toLowerCase().includes(qNorm) &&
          !it.type.toLowerCase().includes(qNorm)
        ) {
          continue;
        }
        pool.push({ item: it, tierName: t.name, tierColor: t.color });
      }
    }
    return pool;
  })();

  const activeBoxIsNew = activeBox ? isNewBox(activeBox.added) : false;
  const activeBoxIsUpdated = activeBox ? isUpdatedBox(activeBox.updated) : false;
  const priceLabel = activeBox ? getBoxPriceInfo(activeBox.id, gameData) : `${boxes.length} box`;

  return (
    <main id="main" className="wrap compact-main page-enter">
      <div className="compact-bar">
        <div className="compact-bar-title">
          <h1 className="compact-h1">Box &amp; Gacha</h1>
          {activeBoxIsNew && (
            <span className="badge-new badge-inline" title="Box baru masuk web">
              NEW
            </span>
          )}
          {activeBoxIsUpdated && (
            <span className="badge-updated badge-inline" title="Box baru diperbarui di web">
              UPDATED
            </span>
          )}
          <span className="muted-sm">{priceLabel}</span>
        </div>
        <div className="pill-tabs" role="tablist" aria-label="Pilih Box">
          <button
            type="button"
            role="tab"
            aria-selected={effectiveAllMode}
            className={effectiveAllMode ? 'pill-tab is-active' : 'pill-tab'}
            onClick={() => selectBox('all')}
          >
            <span>Semua</span>
            <span className="pill-count">{formatNumber(allItemsCount)}</span>
          </button>
          {boxes.map((box) => {
            const isActive = !effectiveAllMode && box.id === activeBox?.id;
            const boxNew = isNewBox(box.added);
            const boxUpdated = isUpdatedBox(box.updated);
            return (
              <button
                key={box.id}
                type="button"
                role="tab"
                aria-selected={isActive}
                className={isActive ? 'pill-tab is-active' : 'pill-tab'}
                onClick={() => selectBox(box.id)}
              >
                <span>{BOX_LABELS[box.id] ?? box.id}</span>
                {boxNew && (
                  <span className="badge-new badge-inline badge-xs" title="Box baru masuk web">
                    NEW
                  </span>
                )}
                {boxUpdated && (
                  <span className="badge-updated badge-inline badge-xs" title="Box baru diperbarui di web">
                    UPDATED
                  </span>
                )}
                <span className="pill-count">{box.totalItems}</span>
              </button>
            );
          })}
        </div>
      </div>

      <section className="tier-card compact-panel">
        <div className="box-right-head">
          <div className="tier-pill-row" role="tablist" aria-label="Filter isi box">
            {effectiveAllMode ? (
              <>
                {(
                  [
                    ['all', 'Semua'],
                    ['car', 'Mobil saja'],
                    ['other', 'Item lain'],
                  ] as const
                ).map(([val, lbl]) => (
                  <button
                    key={val}
                    type="button"
                    role="tab"
                    aria-selected={allTypeFilter === val}
                    className={allTypeFilter === val ? 'tier-chip is-active' : 'tier-chip'}
                    onClick={() => setAllTypeFilter(val)}
                  >
                    <span>{lbl}</span>
                  </button>
                ))}
              </>
            ) : (
              <>
                <button
                  type="button"
                  role="tab"
                  aria-selected={selectedTierIdx === -1}
                  className={selectedTierIdx === -1 ? 'tier-chip is-active' : 'tier-chip'}
                  onClick={() => setSelectedTierIdx(-1)}
                >
                  <span>Semua</span>
                  <span className="chip-pct">{activeBox.totalItems}</span>
                </button>
                {activeBox.tiers.map((tier, idx) => {
                  const isSel = selectedTierIdx === idx;
                  return (
                    <button
                      key={`${tier.name}-${idx}`}
                      type="button"
                      role="tab"
                      aria-selected={isSel}
                      className={isSel ? 'tier-chip is-active' : 'tier-chip'}
                      style={{ '--tier-color': tier.color } as CSSProperties}
                      onClick={() => setSelectedTierIdx(idx)}
                    >
                      <span className="chip-dot" aria-hidden="true" />
                      <span>{tier.name}</span>
                      <span className="chip-pct">{formatPct(tier.effChance)}</span>
                    </button>
                  );
                })}
              </>
            )}
          </div>

          <div className="box-head-right-ctrl">
            {!effectiveAllMode && (
              <label className="toggle-chip">
                <input
                  type="checkbox"
                  checked={carsOnly}
                  onChange={(e) => setCarsOnly(e.target.checked)}
                />
                <span>Mobil saja</span>
              </label>
            )}
            <div className="search-wrap search-compact">
              <Search className="search-ico" strokeWidth={1.75} aria-hidden="true" />
              <input
                type="search"
                className="search-input search-input-plain"
                placeholder="Cari item atau mobil..."
                value={itemQuery}
                onChange={(e) => setItemQuery(e.target.value)}
                aria-label="Cari item di dalam box"
              />
            </div>
          </div>
        </div>

        <div className="panel-scroll box-items-scroll">
          <div
            className="tier-grid panel-enter"
            key={`${effectiveAllMode ? 'all' : activeBox.id}-${effectiveAllMode ? allTypeFilter : selectedTierIdx}-${carsOnly ? 'c' : 'a'}`}
          >
            {displayedItems.map(({ boxLabel, item, tierName, tierColor }, idx) => {
              const tierStyle = { '--tier-color': tierColor } as CSSProperties;
              const itemNew = isNewBox(item.added);
              const itemUpdated = isUpdatedBox(item.updated);
              const content = (
                <>
                  {item.imgId ? (
                    <img
                      src={`/assets/${item.imgId}.webp`}
                      alt=""
                      className="box-item-thumb"
                      loading="lazy"
                    />
                  ) : (
                    <div className="box-item-thumb box-item-empty">
                      <Gift className="ico-sm" aria-hidden="true" />
                    </div>
                  )}
                  <div className="box-item-meta">
                    <div className="box-item-head">
                      <span className="box-item-name">{item.displayName}</span>
                      {itemNew && (
                        <span className="badge-new badge-inline badge-xs" title="Item baru di box">
                          NEW
                        </span>
                      )}
                      {itemUpdated && (
                        <span className="badge-updated badge-inline badge-xs" title="Item diperbarui di box">
                          UPDATED
                        </span>
                      )}
                    </div>
                    <span className="box-item-sub">
                      {boxLabel ? `${boxLabel} · ` : ''}
                      <span className="tier-label-accent" style={tierStyle}>{tierName}</span> · {formatPct(item.chance)}
                    </span>
                  </div>
                </>
              );
              return item.slug ? (
                <Link
                  key={`${boxLabel ?? ''}-${item.name}-${idx}`}
                  to={`/car/${item.slug}`}
                  className="box-item is-link"
                >
                  {content}
                </Link>
              ) : (
                <div key={`${boxLabel ?? ''}-${item.name}-${idx}`} className="box-item">
                  {content}
                </div>
              );
            })}
            {displayedItems.length === 0 && (
              <p className="muted-sm pad-sm">Tidak ada item yang cocok.</p>
            )}
          </div>
        </div>
      </section>
    </main>
  );
}
