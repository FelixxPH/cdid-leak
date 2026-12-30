import { Image as ImageIcon, Plus, RefreshCw, Search, X } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Link, useSearchParams } from 'react-router-dom';
import {
  getCachedCatalog,
  getCachedGameData,
  loadCarDetail,
  loadCatalog,
  loadGameData,
} from '../lib/catalog';
import { formatNumber, formatRupiah } from '../lib/format';
import type { CarDetail, CarSummary, CatalogData, GameData } from '../types';

const TUNING_LABELS: Record<string, string> = {
  ecu: 'ECU',
  internals: 'Internals',
  turbo: 'Turbo',
  supercharger: 'Supercharger',
  twincharger: 'TwinCharger',
};

const PASS_LABELS: Record<string, string> = {
  LimitedCar: 'Limited',
  ExclusiveCar: 'Exclusive',
  LuxuryCar: 'Luxury Pass',
  RareImportCar: 'Rare Imports',
  RetroCar: 'Retro Pass',
  EmergencyCar: 'Emergency',
  NewCar: 'New',
};

export function ComparePage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [catalog, setCatalog] = useState<CatalogData | null>(() => getCachedCatalog());
  const [gameData, setGameData] = useState<GameData | null>(() => getCachedGameData());
  const [details, setDetails] = useState<Record<string, CarDetail | null>>({});
  const [pickerSlot, setPickerSlot] = useState<number | null>(() => {
    const raw = searchParams.get('pick');
    if (raw === '0' || raw === '1' || raw === '2') return Number(raw);
    return null;
  });
  const [pickerQuery, setPickerQuery] = useState(() => {
    const raw = searchParams.get('pick');
    if (raw === '0' || raw === '1' || raw === '2') return searchParams.get('pq') ?? '';
    return '';
  });
  const requestedRef = useRef<Set<string>>(new Set());

  const selectedSlugs = useMemo(() => {
    const raw = searchParams.get('cars') ?? '';
    return raw
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)
      .slice(0, 3);
  }, [searchParams]);

  useEffect(() => {
    document.title = 'Bandingkan Mobil | CDID Leak - LixLabs';
    let active = true;
    const tasks: Promise<unknown>[] = [];
    if (!getCachedCatalog()) {
      tasks.push(
        loadCatalog().then((cat) => {
          if (active) setCatalog(cat);
        }),
      );
    }
    if (!getCachedGameData()) {
      tasks.push(
        loadGameData().then((gd) => {
          if (active) setGameData(gd);
        }),
      );
    }
    void Promise.all(tasks);
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    selectedSlugs.forEach((slug) => {
      if (requestedRef.current.has(slug)) return;
      requestedRef.current.add(slug);
      loadCarDetail(slug)
        .then((det) => {
          if (active) setDetails((prev) => ({ ...prev, [slug]: det }));
        })
        .catch(() => {
          if (active) setDetails((prev) => ({ ...prev, [slug]: null }));
        });
    });
    return () => {
      active = false;
    };
  }, [selectedSlugs]);

  useEffect(() => {
    if (pickerSlot === null) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setPickerSlot(null);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [pickerSlot]);

  useEffect(() => {
    const next = new URLSearchParams(searchParams);
    if (pickerSlot !== null) {
      next.set('pick', String(pickerSlot));
      const pq = pickerQuery.trim();
      if (pq) next.set('pq', pq);
      else next.delete('pq');
    } else {
      next.delete('pick');
      next.delete('pq');
    }
    if (next.toString() !== searchParams.toString()) {
      setSearchParams(next, { replace: true });
    }
  }, [pickerSlot, pickerQuery, searchParams, setSearchParams]);

  const setSlugs = (next: string[]) => {
    setSearchParams(
      (prev) => {
        const params = new URLSearchParams(prev);
        if (next.length > 0) params.set('cars', next.join(','));
        else params.delete('cars');
        return params;
      },
      { replace: true },
    );
  };

  const handlePickCar = (car: CarSummary) => {
    const next = [...selectedSlugs];
    if (pickerSlot !== null && pickerSlot < next.length) {
      next[pickerSlot] = car.slug;
    } else if (!next.includes(car.slug) && next.length < 3) {
      next.push(car.slug);
    }
    setSlugs(next);
    setPickerSlot(null);
    setPickerQuery('');
  };

  const handleQuickAdd = (car: CarSummary) => {
    if (selectedSlugs.includes(car.slug) || selectedSlugs.length >= 3) return;
    setSlugs([...selectedSlugs, car.slug]);
  };

  const handleRemove = (index: number) => {
    setSlugs(selectedSlugs.filter((_, i) => i !== index));
  };

  const selectedCars = useMemo(() => {
    if (!catalog) return [];
    return selectedSlugs
      .map((slug) => catalog.slugMap.get(slug))
      .filter((c): c is CarSummary => Boolean(c));
  }, [catalog, selectedSlugs]);

  const quickPickCars = useMemo(() => {
    if (!catalog) return [];
    return catalog.cars
      .filter((c) => Boolean(c.imgId) && c.cost !== null)
      .slice()
      .sort((a, b) => (b.speed ?? 0) - (a.speed ?? 0))
      .slice(0, 6);
  }, [catalog]);

  const pickerResults = useMemo(() => {
    if (!catalog) return [];
    const q = pickerQuery.trim().toLowerCase();
    const list = q ? catalog.cars.filter((c) => c.find.includes(q)) : catalog.cars.slice(0, 36);
    return list.slice(0, 36);
  }, [catalog, pickerQuery]);

  const sellRate = gameData?.vehiclePrices.SellRate ?? 0.8;
  const hpLvl3 = gameData?.vehiclePrices.HorsepowerLevel3 ?? 1.5;

  const rows: {
    label: string;
    values: (string | number | null)[];
    mode?: 'max' | 'min';
    format?: (v: string | number | null) => string;
  }[] = useMemo(() => {
    return [
      {
        label: 'Harga Beli',
        values: selectedCars.map((c) => c.cost),
        mode: 'min',
        format: (v) => (typeof v === 'number' ? formatRupiah(v) : '-'),
      },
      {
        label: `Harga Jual (${Math.round(sellRate * 100)}%)`,
        values: selectedCars.map((c) => (c.cost !== null ? Math.round(c.cost * sellRate) : null)),
        format: (v) => (typeof v === 'number' ? formatRupiah(v) : '-'),
      },
      {
        label: 'HP (Stock)',
        values: selectedCars.map((c) => c.hp),
        mode: 'max',
        format: (v) => (typeof v === 'number' ? formatNumber(v, '', ' HP') : '-'),
      },
      {
        label: 'Max HP (Lv 3)',
        values: selectedCars.map((c) => {
          if (c.hp === null) return null;
          const hasInt = details[c.slug]?.extra?.tuning?.includes('internals');
          return hasInt ? Math.round(c.hp * hpLvl3) : c.hp;
        }),
        mode: 'max',
        format: (v) => (typeof v === 'number' ? formatNumber(v, '', ' HP') : '-'),
      },
      {
        label: 'Top Speed',
        values: selectedCars.map((c) => c.speed),
        mode: 'max',
        format: (v) => (typeof v === 'number' ? formatNumber(v, '', ' km/h') : '-'),
      },
      {
        label: 'Brake Force',
        values: selectedCars.map((c) => c.brake),
        mode: 'max',
        format: (v) => (typeof v === 'number' ? formatNumber(v) : '-'),
      },
      {
        label: 'Kursi · Aspirasi',
        values: selectedCars.map((c) => `${c.seat ?? '-'} kursi · ${c.asp}`),
      },
      {
        label: 'Rp / HP',
        values: selectedCars.map((c) =>
          c.cost && c.hp && c.hp > 0 ? Math.round(c.cost / c.hp) : null,
        ),
        mode: 'min',
        format: (v) => (typeof v === 'number' ? formatRupiah(v) : '-'),
      },
      {
        label: 'Rp / km/h',
        values: selectedCars.map((c) =>
          c.cost && c.speed && c.speed > 0 ? Math.round(c.cost / c.speed) : null,
        ),
        mode: 'min',
        format: (v) => (typeof v === 'number' ? formatRupiah(v) : '-'),
      },
      {
        label: 'Dealership',
        values: selectedCars.map((c) => c.dealer),
      },
      {
        label: 'BBM',
        values: selectedCars.map((c) => {
          const fuels = details[c.slug]?.extra?.fuels;
          return fuels && fuels.length > 0 ? fuels.join(', ') : c.fuel;
        }),
      },
      {
        label: 'Tuning',
        values: selectedCars.map((c) => {
          const ex = details[c.slug]?.extra;
          if (ex?.noMod) return 'Tidak bisa dimodif';
          if (ex?.tuning && ex.tuning.length > 0) {
            return ex.tuning.map((t) => TUNING_LABELS[t] ?? t).join(', ');
          }
          return '-';
        }),
      },
      {
        label: 'Akses',
        values: selectedCars.map((c) => {
          const passes = details[c.slug]?.extra?.passes;
          return passes && passes.length > 0
            ? passes.map((p) => PASS_LABELS[p] ?? p).join(', ')
            : 'Standar';
        }),
      },
    ];
  }, [selectedCars, details, sellRate, hpLvl3]);

  const getWinnerValue = (values: (string | number | null)[], mode?: 'max' | 'min') => {
    if (!mode || selectedCars.length < 2) return null;
    const nums = values.filter((v): v is number => typeof v === 'number' && Number.isFinite(v));
    if (nums.length < 2) return null;
    return mode === 'max' ? Math.max(...nums) : Math.min(...nums);
  };

  return (
    <main id="main" className="wrap compact-main page-enter">
      <div className="compact-bar">
        <div className="compact-bar-title">
          <h1 className="compact-h1">Bandingkan Mobil</h1>
          <span className="muted-sm">Maks. 3 mobil</span>
        </div>

        {selectedCars.length < 3 && (
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => {
              setPickerSlot(selectedCars.length);
              setPickerQuery('');
            }}
          >
            <Plus className="ico-sm" strokeWidth={2} aria-hidden="true" />
            <span>Tambah mobil</span>
          </button>
        )}
      </div>

      {selectedCars.length > 0 ? (
        <div className="panel-enter compare-stack">
          <div className="compare-cards-grid" aria-label="Mobil yang dibandingkan">
            {selectedCars.map((car, idx) => {
              const summary = [
                car.dealer,
                formatNumber(car.hp, '', ' HP'),
                formatNumber(car.speed, '', ' km/h'),
              ].join(' · ');

              return (
                <article key={car.slug} className="compare-car-card">
                  <Link className="compare-car-media" to={`/car/${car.slug}`}>
                    {car.imgId ? (
                      <img
                        src={`/assets/${car.imgId}.webp`}
                        alt={car.name}
                        width={320}
                        height={200}
                        loading="eager"
                        decoding="async"
                      />
                    ) : (
                      <span className="ph-wrap" aria-hidden="true">
                        <ImageIcon size={28} strokeWidth={1.4} />
                      </span>
                    )}
                  </Link>
                  <div className="compare-car-body">
                    <Link className="compare-car-title" to={`/car/${car.slug}`} title={car.name}>
                      {car.name}
                    </Link>
                    <span className="compare-car-price tabular">{formatRupiah(car.cost)}</span>
                    <span className="compare-car-meta" title={summary}>
                      {summary}
                    </span>
                    <div className="compare-car-actions">
                      <button
                        type="button"
                        className="btn btn-quiet btn-sm"
                        onClick={() => {
                          setPickerSlot(idx);
                          setPickerQuery('');
                        }}
                      >
                        <RefreshCw className="ico-xs" strokeWidth={1.75} aria-hidden="true" />
                        <span>Ganti</span>
                      </button>
                      <button
                        type="button"
                        className="btn btn-quiet btn-sq"
                        onClick={() => handleRemove(idx)}
                        aria-label={`Hapus ${car.name}`}
                      >
                        <X className="ico-sm" aria-hidden="true" />
                      </button>
                    </div>
                  </div>
                </article>
              );
            })}

            {selectedCars.length < 3 && (
              <button
                type="button"
                className="compare-car-add"
                onClick={() => {
                  setPickerSlot(selectedCars.length);
                  setPickerQuery('');
                }}
              >
                <Plus className="ico" strokeWidth={1.75} aria-hidden="true" />
                <span>Tambah mobil</span>
                <span className="muted-sm">Slot {selectedCars.length + 1}/3</span>
              </button>
            )}
          </div>

          <div className="compare-table-wrap">
            <table className="compare-table">
              <thead>
                <tr>
                  <th>Spek</th>
                  {selectedCars.map((c) => (
                    <th key={c.slug}>
                      <Link to={`/car/${c.slug}`} className="flx-link link-bare">
                        {c.name}
                      </Link>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => {
                  const winner = getWinnerValue(row.values, row.mode);
                  return (
                    <tr key={row.label}>
                      <td className="compare-label">{row.label}</td>
                      {row.values.map((val, i) => {
                        const isWinner =
                          winner !== null && typeof val === 'number' && val === winner;
                        const display = row.format ? row.format(val) : String(val ?? '-');
                        return (
                          <td
                            key={selectedCars[i].slug}
                            className={isWinner ? 'compare-val is-winner' : 'compare-val'}
                          >
                            {display}
                          </td>
                        );
                      })}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <section className="compare-empty-wrap panel-enter">
          <div className="empty-compare">
            <p className="muted-sm">Pilih hingga 3 mobil untuk dibandingkan.</p>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => {
                setPickerSlot(0);
                setPickerQuery('');
              }}
            >
              <Plus className="ico-sm" aria-hidden="true" />
              <span>Pilih mobil</span>
            </button>
          </div>

          {quickPickCars.length > 0 && (
            <div className="compare-suggest">
              <h2 className="section-h2">Pilih cepat</h2>
              <div className="grid-cards">
                {quickPickCars.map((car) => (
                  <button
                    key={car.slug}
                    type="button"
                    className="card compare-quick-card"
                    onClick={() => handleQuickAdd(car)}
                  >
                    <div className="card-media">
                      <img
                        src={`/assets/${car.imgId}.webp`}
                        alt={car.name}
                        width={240}
                        height={150}
                        loading="lazy"
                        decoding="async"
                        className="is-loaded"
                      />
                    </div>
                    <div className="card-body ta-left">
                      <span className="card-name" title={car.name}>
                        {car.name}
                      </span>
                      <span className="card-cost">{formatRupiah(car.cost)}</span>
                      <span className="card-meta">
                        {formatNumber(car.hp, '', ' HP')} · {formatNumber(car.speed, '', ' km/h')}
                      </span>
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}
        </section>
      )}

      {pickerSlot !== null &&
        createPortal(
          <div
            className="picker-backdrop"
            role="dialog"
            aria-modal="true"
            aria-label="Pilih mobil"
            onClick={() => setPickerSlot(null)}
          >
            <div className="picker-modal" onClick={(e) => e.stopPropagation()}>
              <div className="sim-head">
                <h2 className="section-h2">Pilih mobil ({pickerSlot + 1}/3)</h2>
                <button
                  type="button"
                  className="btn btn-quiet btn-sq"
                  onClick={() => setPickerSlot(null)}
                  aria-label="Tutup"
                >
                  <X className="ico-sm" aria-hidden="true" />
                </button>
              </div>
              <div className="search-wrap">
                <Search className="search-ico" strokeWidth={1.75} aria-hidden="true" />
                <input
                  type="search"
                  className="search-input search-input-plain"
                  placeholder="Cari nama mobil atau dealer..."
                  value={pickerQuery}
                  onChange={(e) => setPickerQuery(e.target.value)}
                  autoFocus
                />
              </div>
              <div className="panel-scroll picker-scroll">
                <div className="tier-grid">
                  {pickerResults.map((car) => (
                    <button
                      key={car.slug}
                      type="button"
                      className="box-item is-link"
                      onClick={() => handlePickCar(car)}
                    >
                      {car.imgId ? (
                        <img
                          src={`/assets/${car.imgId}.webp`}
                          alt=""
                          className="box-item-thumb"
                          loading="lazy"
                        />
                      ) : (
                        <div className="box-item-thumb box-item-empty" />
                      )}
                      <div className="box-item-meta ta-left">
                        <span className="box-item-name">{car.name}</span>
                        <span className="box-item-sub">
                          {formatRupiah(car.cost)} · {car.hp ?? '-'} HP
                        </span>
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>,
          document.body,
        )}
    </main>
  );
}
