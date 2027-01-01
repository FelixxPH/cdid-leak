import { Gift, RotateCcw, Search, Shuffle } from 'lucide-react';
import { type CSSProperties, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { getCachedGameData, loadGameData } from '../lib/catalog';
import { formatNumber, formatRupiah, isNewBox, isUpdatedBox } from '../lib/format';
import type { GachaBox, GachaItem, GachaTier, GameData } from '../types';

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

interface PullResult {
  id: number;
  tierName: string;
  tierColor: string;
  item: GachaItem;
  isTopTier: boolean;
}

function formatPct(fraction: number): string {
  const pct = fraction * 100;
  if (pct <= 0) return '0%';
  if (pct < 0.01) return `${pct.toFixed(4)}%`;
  if (pct < 0.1) return `${pct.toFixed(3)}%`;
  if (pct < 1) return `${pct.toFixed(2)}%`;
  return `${pct % 1 === 0 ? pct.toFixed(0) : pct.toFixed(2)}%`;
}

function spinsForProbability(p: number, targetProb: number): number | null {
  if (p <= 0) return null;
  if (p >= 1) return 1;
  return Math.ceil(Math.log(1 - targetProb) / Math.log(1 - p));
}

function rollBox(box: GachaBox, nextId: number): PullResult {
  const r = Math.random();
  let chosen: GachaTier = box.tiers[box.tiers.length - 1];
  for (const tier of box.tiers) {
    if (r <= tier.chance) {
      chosen = tier;
      break;
    }
  }
  const items = chosen.items.length > 0 ? chosen.items : [];
  const item = items[Math.floor(Math.random() * items.length)] ?? {
    type: 'Cash',
    name: '0',
    displayName: 'Kosong',
    imgId: null,
    chance: 0,
  };
  return {
    id: nextId,
    tierName: chosen.name,
    tierColor: chosen.color,
    item,
    isTopTier: chosen === box.tiers[0],
  };
}

function getBoxPriceInfo(
  boxId: string,
  game: GameData,
): { label: string; unit: 'cash' | 'minigame' | 'robux' | 'none'; amount: number } {
  const meta = game.gacha.meta;
  if (boxId === 'MinigameBox') {
    const amt = Number(meta.MinigameBoxPrice ?? 20);
    return { label: `${formatNumber(amt)} Poin`, unit: 'minigame', amount: amt };
  }
  if (boxId === 'CommonBox') {
    const amt = Number(meta.CommonBoxPrice ?? 100000000);
    return { label: formatRupiah(amt), unit: 'cash', amount: amt };
  }
  if (boxId === 'RobuxBox' || boxId === 'LimitedBox') {
    const prod = game.products.box[0];
    const amt = prod?.price ?? Number(meta.Crates ?? 45);
    return { label: `${formatNumber(amt)} Robux`, unit: 'robux', amount: amt };
  }
  if (boxId === 'RaidBox') return { label: 'Reward Raid', unit: 'none', amount: 0 };
  if (boxId === 'GamepassBox') return { label: 'Event', unit: 'none', amount: 0 };
  return { label: 'Drop / Event', unit: 'none', amount: 0 };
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
  const prevBoxIdRef = useRef<string | null>(null);

  const [pulls, setPulls] = useState<PullResult[]>([]);
  const [lastBatch, setLastBatch] = useState<PullResult[]>([]);
  const [pullSeq, setPullSeq] = useState(1);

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
    const currId = activeBox?.id ?? null;
    if (prevBoxIdRef.current !== null && currId !== null && prevBoxIdRef.current !== currId) {
      setPulls([]);
      setLastBatch([]);
    }
    if (currId !== null) {
      prevBoxIdRef.current = currId;
    }
  }, [activeBox?.id]);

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
    setPulls([]);
    setLastBatch([]);
    const next = new URLSearchParams(searchParams);
    next.set('box', boxId);
    next.delete('tier');
    next.delete('q');
    setSearchParams(next, { replace: true });
  };

  const handleSpin = (count: number) => {
    if (!activeBox) return;
    const batch: PullResult[] = [];
    for (let i = 0; i < count; i += 1) {
      batch.push(rollBox(activeBox, pullSeq + i));
    }
    setPullSeq((s) => s + count);
    setLastBatch(batch);
    setPulls((prev) => [...batch, ...prev].slice(0, 200));
  };

  const priceInfo = activeBox && gameData ? getBoxPriceInfo(activeBox.id, gameData) : null;
  const totalPulls = pulls.length;
  const topTier = activeBox?.tiers[0] ?? null;
  const topTierHits = pulls.filter((p) => p.isTopTier).length;
  const totalSpentLabel = useMemo(() => {
    if (!priceInfo || priceInfo.amount <= 0 || totalPulls === 0) return '-';
    const total = priceInfo.amount * totalPulls;
    if (priceInfo.unit === 'cash') return formatRupiah(total);
    if (priceInfo.unit === 'minigame') return `${formatNumber(total)} Poin`;
    if (priceInfo.unit === 'robux') return `${formatNumber(total)} R$`;
    return '-';
  }, [priceInfo, totalPulls]);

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

  const spins50 = topTier ? spinsForProbability(topTier.effChance, 0.5) : null;
  const spins90 = topTier ? spinsForProbability(topTier.effChance, 0.9) : null;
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
          <span className="muted-sm">{priceInfo?.label}</span>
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

      <div className="boxes-split">
        <section className="sim-panel compact-panel">
          <div className="sim-head">
            <div>
              <h2 className="section-h2">
                <Shuffle className="ico-sm" aria-hidden="true" /> Simulator
              </h2>
              <p className="muted-sm">
                50%/90% {topTier?.name}: {spins50 ? `${formatNumber(spins50)} / ${formatNumber(spins90 ?? 0)}×` : '-'}
              </p>
            </div>
            <div className="sim-actions">
              <button className="btn btn-primary btn-sm" type="button" onClick={() => handleSpin(1)}>
                1×
              </button>
              <button className="btn btn-quiet btn-sm" type="button" onClick={() => handleSpin(10)}>
                10×
              </button>
              <button
                className="btn btn-quiet btn-sm"
                type="button"
                onClick={() => {
                  setPulls([]);
                  setLastBatch([]);
                }}
                disabled={totalPulls === 0}
                aria-label="Reset simulasi"
              >
                <RotateCcw className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
              </button>
            </div>
          </div>

          <div className="sim-stats-3">
            <div className="mini-stat">
              <span className="mini-stat-label">Spin</span>
              <strong className="mini-stat-val">{formatNumber(totalPulls)}</strong>
            </div>
            <div className="mini-stat">
              <span className="mini-stat-label">Biaya</span>
              <strong className="mini-stat-val">{totalSpentLabel}</strong>
            </div>
            <div className="mini-stat">
              <span className="mini-stat-label">{topTier?.name ?? 'Top'}</span>
              <strong className="mini-stat-val">{topTierHits}×</strong>
            </div>
          </div>

          <div className="panel-scroll sim-scroll">
            {lastBatch.length > 0 ? (
              <div key={pullSeq} className="sim-results-col spin-enter">
                {lastBatch.map((res) => {
                  const tierStyle = { '--tier-color': res.tierColor } as CSSProperties;
                  const body = (
                    <>
                      <span className="tier-dot" aria-hidden="true" />
                      {res.item.imgId ? (
                        <img
                          src={`/assets/${res.item.imgId}.webp`}
                          alt=""
                          className="sim-thumb"
                          loading="lazy"
                        />
                      ) : (
                        <div className="sim-thumb sim-thumb-empty">
                          <Gift className="ico-sm" aria-hidden="true" />
                        </div>
                      )}
                      <div className="sim-res-meta">
                        <span className="sim-res-tier">{res.tierName}</span>
                        <span className="sim-res-name">{res.item.displayName}</span>
                      </div>
                    </>
                  );
                  return res.item.slug ? (
                    <Link
                      key={res.id}
                      to={`/car/${res.item.slug}`}
                      className={res.isTopTier ? 'sim-card is-top' : 'sim-card'}
                      style={tierStyle}
                    >
                      {body}
                    </Link>
                  ) : (
                    <div
                      key={res.id}
                      className={res.isTopTier ? 'sim-card is-top' : 'sim-card'}
                      style={tierStyle}
                    >
                      {body}
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="empty-sim">
                <Gift className="ico-sm" aria-hidden="true" />
                <span>Klik 1× atau 10× untuk simulasi.</span>
              </div>
            )}
          </div>
        </section>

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
      </div>
    </main>
  );
}
