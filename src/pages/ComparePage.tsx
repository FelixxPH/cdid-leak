import { m } from 'framer-motion';
import { Plus, Search, X } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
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

const EASE = [0.16, 1, 0.3, 1] as const;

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
  const [pickerSlot, setPickerSlot] = useState<number | null>(null);
  const [pickerQuery, setPickerQuery] = useState('');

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
    Promise.all([
      catalog ? Promise.resolve(catalog) : loadCatalog(),
      gameData ? Promise.resolve(gameData) : loadGameData(),
    ]).then(([cat, gd]) => {
      if (!active) return;
      setCatalog(cat);
      setGameData(gd);
    });
    return () => {
      active = false;
    };
  }, [catalog, gameData]);

  useEffect(() => {
    let active = true;
    selectedSlugs.forEach((slug) => {
      if (slug in details) return;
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
  }, [selectedSlugs, details]);

  const setSlugs = (next: string[]) => {
    const params = new URLSearchParams(searchParams);
    if (next.length > 0) params.set('cars', next.join(','));
    else params.delete('cars');
    setSearchParams(params, { replace: true });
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

  const handleRemove = (index: number) => {
    setSlugs(selectedSlugs.filter((_, i) => i !== index));
  };

  const selectedCars = useMemo(() => {
    if (!catalog) return [];
    return selectedSlugs
      .map((slug) => catalog.slugMap.get(slug))
      .filter((c): c is CarSummary => Boolean(c));
  }, [catalog, selectedSlugs]);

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
        label: 'Horsepower (Stock)',
        values: selectedCars.map((c) => c.hp),
        mode: 'max',
        format: (v) => (typeof v === 'number' ? formatNumber(v, '', ' HP') : '-'),
      },
      {
        label: 'Max HP (Internals Lv 3)',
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
        label: 'Rasio Rp / HP',
        values: selectedCars.map((c) =>
          c.cost && c.hp && c.hp > 0 ? Math.round(c.cost / c.hp) : null,
        ),
        mode: 'min',
        format: (v) => (typeof v === 'number' ? formatRupiah(v) : '-'),
      },
      {
        label: 'Rasio Rp / km/h',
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
        label: 'Bahan Bakar',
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
        label: 'Akses / Gamepass',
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
    <m.main
      id="main"
      className="wrap compact-main"
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.2, ease: EASE }}
    >
      {/* Compact Header + Inline Slot Chips */}
      <div className="compact-bar">
        <div className="compact-bar-title">
          <h1 className="compact-h1">Bandingkan Mobil</h1>
          <span className="muted-sm">Maks. 3 mobil</span>
        </div>

        <div className="compare-bar-slots">
          {selectedCars.map((car, idx) => (
            <div key={car.slug} className="compare-chip">
              {car.imgId ? (
                <img src={`/assets/${car.imgId}.webp`} alt="" className="compare-chip-img" />
              ) : (
                <div className="compare-chip-img compare-thumb-empty" />
              )}
              <button
                type="button"
                className="compare-chip-name"
                onClick={() => {
                  setPickerSlot(idx);
                  setPickerQuery('');
                }}
                title="Klik untuk ganti mobil"
              >
                {car.name}
              </button>
              <button
                type="button"
                className="compare-chip-x"
                onClick={() => handleRemove(idx)}
                aria-label={`Hapus ${car.name}`}
              >
                <X className="ico-xs" aria-hidden="true" />
              </button>
            </div>
          ))}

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
      </div>

      {/* Comparison Table */}
      {selectedCars.length > 0 ? (
        <div className="compare-table-wrap compact-table-wrap">
          <table className="compare-table compact-table">
            <thead>
              <tr>
                <th>Spesifikasi</th>
                {selectedCars.map((c) => (
                  <th key={c.slug}>
                    <Link to={`/car/${c.slug}`} className="flx-link" style={{ padding: 0 }}>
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
      ) : (
        <div className="empty-compare">
          <p className="muted-sm">
            Belum ada mobil dipilih. Klik &ldquo;Tambah mobil&rdquo; di atas untuk mulai
            membandingkan.
          </p>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => {
              setPickerSlot(0);
              setPickerQuery('');
            }}
          >
            <Plus className="ico-sm" aria-hidden="true" /> Pilih mobil pertama
          </button>
        </div>
      )}

      {/* Floating Modal Car Picker */}
      {pickerSlot !== null && (
        <div
          className="picker-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label="Pilih mobil"
          onClick={() => setPickerSlot(null)}
        >
          <div className="picker-modal" onClick={(e) => e.stopPropagation()}>
            <div className="sim-head">
              <h2 className="section-h2">Pilih mobil (Slot {pickerSlot + 1})</h2>
              <button
                type="button"
                className="btn btn-quiet btn-sm"
                onClick={() => setPickerSlot(null)}
              >
                <X className="ico-sm" aria-hidden="true" />
              </button>
            </div>
            <div className="search-wrap">
              <Search className="search-ico" strokeWidth={1.75} aria-hidden="true" />
              <input
                type="search"
                className="search-input"
                placeholder="Ketik nama mobil, merek, atau dealer..."
                value={pickerQuery}
                onChange={(e) => setPickerQuery(e.target.value)}
                autoFocus
              />
            </div>
            <div className="panel-scroll picker-scroll">
              <div className="tier-grid compact-grid">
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
                    <div className="box-item-meta" style={{ textAlign: 'left' }}>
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
        </div>
      )}
    </m.main>
  );
}
