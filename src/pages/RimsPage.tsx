import { Check, Disc3, Search } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { getCachedGameData, loadGameData } from '../lib/catalog';
import { copyText, formatNumber, isNewItem, isUpdatedItem } from '../lib/format';
import type { GameData } from '../types';

type RimFilter = 'all' | 'new' | 'updated' | 'used';

const PAGE_SIZE = 72;

export function RimsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [gameData, setGameData] = useState<GameData | null>(() => getCachedGameData());
  const [loading, setLoading] = useState(() => !getCachedGameData());
  const [query, setQuery] = useState(() => searchParams.get('id') ?? searchParams.get('q') ?? '');
  const [filter, setFilter] = useState<RimFilter>('all');
  const [limit, setLimit] = useState(PAGE_SIZE);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  useEffect(() => {
    document.title = 'Galeri Velg | CDID Leak - LixLabs';
    if (getCachedGameData()) return;
    let active = true;
    setLoading(true);
    loadGameData()
      .then((gd) => {
        if (active) setGameData(gd);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const rims = gameData?.rims ?? [];
  const highlightedId = searchParams.get('id') ?? '';

  const filteredRims = useMemo(() => {
    const q = query.trim().toLowerCase();
    return rims.filter((r) => {
      if (filter === 'new' && !isNewItem(r.added)) return false;
      if (filter === 'updated' && !isUpdatedItem(r.updated)) return false;
      if (filter === 'used' && r.usedByCount <= 0) return false;
      if (q) {
        const hay = `${r.name} ${r.assetId ?? ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [rims, query, filter]);

  const handleCopy = async (assetId: string) => {
    const ok = await copyText(assetId);
    if (!ok) return;
    setCopiedId(assetId);
    window.setTimeout(() => setCopiedId((cur) => (cur === assetId ? null : cur)), 1300);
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

  return (
    <main id="main" className="wrap compact-main rims-page page-enter">
      <div className="compact-bar">
        <div className="compact-bar-title">
          <h1 className="compact-h1">Galeri Velg</h1>
          <span className="muted-sm">{formatNumber(filteredRims.length)} / {formatNumber(rims.length)}</span>
        </div>

        <div className="rim-bar-controls">
          <label className="leak-search rim-search">
            <Search size={14} aria-hidden="true" />
            <input
              className="ctl-input"
              type="search"
              placeholder="Cari nama atau ID..."
              value={query}
              onChange={(e) => {
                const val = e.target.value;
                setQuery(val);
                setLimit(PAGE_SIZE);
                if (highlightedId && val !== highlightedId) {
                  const next = new URLSearchParams(searchParams);
                  next.delete('id');
                  setSearchParams(next, { replace: true });
                }
              }}
            />
          </label>

          <div className="chip-row">
            {(
              [
                ['all', 'Semua'],
                ['new', 'Baru'],
                ['updated', 'Diubah'],
                ['used', 'Dipakai'],
              ] as const
            ).map(([val, lbl]) => (
              <button
                key={val}
                type="button"
                className={filter === val ? 'meta-chip is-accent is-btn' : 'meta-chip is-btn'}
                onClick={() => {
                  setFilter(val);
                  setLimit(PAGE_SIZE);
                }}
              >
                {lbl}
              </button>
            ))}
          </div>
        </div>
      </div>

      <section className="compact-panel leak-pane">
        <div className="panel-scroll rim-scroll">
          {filteredRims.length === 0 ? (
            <div className="empty-state">
              <p className="empty-title">Tidak ada velg yang cocok</p>
              <p className="empty-sub">Coba ubah kata kunci pencarian atau filter.</p>
            </div>
          ) : (
            <>
              <div className="rim-grid">
                {filteredRims.slice(0, limit).map((rim) => {
                  const isHighlighted = Boolean(highlightedId && rim.assetId === highlightedId);
                  const isNew = isNewItem(rim.added);
                  const isUpd = isUpdatedItem(rim.updated);
                  return (
                    <article
                      key={rim.name}
                      className={`rim-card${isHighlighted ? ' is-highlighted' : ''}`}
                    >
                      <div className="rim-thumb">
                        {rim.imgId ? (
                          <img
                            src={`/assets/${rim.imgId}.webp`}
                            alt={rim.name}
                            width={112}
                            height={112}
                            loading="lazy"
                            decoding="async"
                          />
                        ) : (
                          <Disc3 size={26} strokeWidth={1.5} aria-hidden="true" />
                        )}
                        {isNew && <span className="badge-new leak-thumb-badge">Baru</span>}
                        {!isNew && isUpd && <span className="badge-updated leak-thumb-badge">Diubah</span>}
                      </div>
                      <div className="rim-body">
                        <div className="rim-name">{rim.name}</div>
                        {rim.assetId && (
                          <button
                            type="button"
                            className="media-id-btn media-id"
                            onClick={() => handleCopy(rim.assetId!)}
                          >
                            {copiedId === rim.assetId ? (
                              <>
                                <Check size={11} aria-hidden="true" /> Tersalin
                              </>
                            ) : (
                              `#${rim.assetId}`
                            )}
                          </button>
                        )}
                        {rim.usedByCount > 0 && (
                          <span className="rim-usage tabular">{rim.usedByCount} mobil</span>
                        )}
                      </div>
                    </article>
                  );
                })}
              </div>

              {filteredRims.length > limit && (
                <div className="leak-more-wrap">
                  <button
                    type="button"
                    className="btn btn-quiet"
                    onClick={() => setLimit((n) => n + PAGE_SIZE)}
                  >
                    Muat lebih banyak ({formatNumber(filteredRims.length - limit)} tersisa)
                  </button>
                </div>
              )}
            </>
          )}
        </div>
      </section>
    </main>
  );
}
