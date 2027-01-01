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
    const raw = Number.parseInt(searchParams.get('tier') ?? '0', 10);
    return Number.isFinite(raw) && raw >= 0 ? raw : 0;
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
  const requestedBox = searchParams.get('box') ?? '';
  const activeBox = useMemo(() => {
    if (boxes.length === 0) return null;
    return boxes.find((b) => b.id.toLowerCase() === requestedBox.toLowerCase()) ?? boxes[0];
  }, [boxes, requestedBox]);

  useEffect(() => {
    const next = new URLSearchParams(searchParams);
    if (selectedTierIdx > 0) next.set('tier', String(selectedTierIdx));
    else next.delete('tier');
    const q = itemQuery.trim();
    if (q) next.set('q', q);
    else next.delete('q');
    if (next.toString() !== searchParams.toString()) {
      setSearchParams(next, { replace: true });
    }
  }, [selectedTierIdx, itemQuery, searchParams, setSearchParams]);

  const selectBox = (boxId: string) => {
    if (boxId === activeBox?.id) return;
    setItemQuery('');
    setSelectedTierIdx(0);
    const next = new URLSearchParams(searchParams);
    next.set('box', boxId);
    next.delete('tier');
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

  if (!gameData || boxes.length === 0 || !activeBox) {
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

  const priceLabel = getBoxPriceInfo(activeBox.id, gameData);
  const safeTierIdx = Math.min(selectedTierIdx, Math.max(0, activeBox.tiers.length - 1));
  const activeTier = activeBox.tiers[safeTierIdx] ?? activeBox.tiers[0];
  const qNorm = itemQuery.trim().toLowerCase();

  const displayedItems = (() => {
    const pool: { item: GachaItem; tierName: string; tierColor: string }[] = [];
    if (qNorm) {
      for (const t of activeBox.tiers) {
        for (const it of t.items) {
          if (
            it.displayName.toLowerCase().includes(qNorm) ||
            it.name.toLowerCase().includes(qNorm) ||
            it.type.toLowerCase().includes(qNorm)
          ) {
            pool.push({ item: it, tierName: t.name, tierColor: t.color });
          }
        }
      }
      return pool;
    }
    if (!activeTier) return [];
    return activeTier.items.map((it) => ({
      item: it,
      tierName: activeTier.name,
      tierColor: activeTier.color,
    }));
  })();

  const activeBoxIsNew = isNewBox(activeBox.added);
  const activeBoxIsUpdated = isUpdatedBox(activeBox.updated);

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
          {boxes.map((box) => {
            const isActive = box.id === activeBox.id;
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
          <div className="tier-pill-row" role="tablist" aria-label="Pilih Tier">
            {activeBox.tiers.map((tier, idx) => {
              const isSel = !qNorm && idx === safeTierIdx;
              return (
                <button
                  key={`${tier.name}-${idx}`}
                  type="button"
                  role="tab"
                  aria-selected={isSel}
                  className={isSel ? 'tier-chip is-active' : 'tier-chip'}
                  style={{ '--tier-color': tier.color } as CSSProperties}
                  onClick={() => {
                    setItemQuery('');
                    setSelectedTierIdx(idx);
                  }}
                >
                  <span className="chip-dot" aria-hidden="true" />
                  <span>{tier.name}</span>
                  <span className="chip-pct">{formatPct(tier.effChance)}</span>
                </button>
              );
            })}
          </div>

          <div className="search-wrap search-compact">
            <Search className="search-ico" strokeWidth={1.75} aria-hidden="true" />
            <input
              type="search"
              className="search-input search-input-plain"
              placeholder="Cari item..."
              value={itemQuery}
              onChange={(e) => setItemQuery(e.target.value)}
              aria-label="Cari item di dalam box"
            />
          </div>
        </div>

        <div className="panel-scroll box-items-scroll">
          <div className="tier-grid panel-enter" key={`${activeBox.id}-${qNorm ? 'q' : safeTierIdx}`}>
            {displayedItems.map(({ item, tierName, tierColor }, idx) => {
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
                      <span className="tier-label-accent" style={tierStyle}>{tierName}</span> · {formatPct(item.chance)}
                    </span>
                  </div>
                </>
              );
              return item.slug ? (
                <Link
                  key={`${item.name}-${idx}`}
                  to={`/car/${item.slug}`}
                  className="box-item is-link"
                >
                  {content}
                </Link>
              ) : (
                <div key={`${item.name}-${idx}`} className="box-item">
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
