import { Check, ChevronDown, X } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { BODYKIT_LABELS, CLASS_LABELS, PLATE_LABELS, formatNumber, getPassLabel } from '../lib/format';
import type { CatalogData, FilterState } from '../types';

interface FilterSheetProps {
  open: boolean;
  onClose: () => void;
  filters: FilterState;
  catalog: CatalogData;
  onChange: (patch: Partial<FilterState>) => void;
  onReset: () => void;
  triggerRef: React.RefObject<HTMLButtonElement | null>;
}

interface AccessMultiSelectProps {
  catalog: CatalogData;
  selected: string[];
  accessMode: FilterState['accessMode'];
  isMobile: boolean;
  onChange: (patch: Partial<FilterState>) => void;
}

function getAccessTokenLabel(token: string): string {
  return token === 'none' ? 'Standar (tanpa badge)' : getPassLabel(token);
}

function AccessMultiSelect({
  catalog,
  selected,
  accessMode,
  isMobile,
  onChange,
}: AccessMultiSelectProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  const canonicalTokens = useMemo(() => [...catalog.accesses, 'none'], [catalog.accesses]);

  const counts = useMemo(() => {
    const map = new Map<string, number>();
    let noneCount = 0;
    for (const car of catalog.cars) {
      if (car.passes.length === 0) {
        noneCount += 1;
      } else {
        for (const pass of car.passes) {
          map.set(pass, (map.get(pass) ?? 0) + 1);
        }
      }
    }
    map.set('none', noneCount);
    return map;
  }, [catalog.cars]);

  useEffect(() => {
    if (!menuOpen) return;

    const onPointerDown = (e: PointerEvent) => {
      if (!isMobile && rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    };

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.stopPropagation();
        setMenuOpen(false);
      }
    };

    document.addEventListener('pointerdown', onPointerDown);
    window.addEventListener('keydown', onKeyDown, true);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('keydown', onKeyDown, true);
    };
  }, [menuOpen, isMobile]);

  const toggleToken = (token: string) => {
    const nextSet = new Set(selected);
    if (nextSet.has(token)) {
      nextSet.delete(token);
    } else {
      nextSet.add(token);
    }
    const ordered = canonicalTokens.filter((t) => nextSet.has(t));
    onChange({
      access: ordered,
      accessMode: ordered.length < 2 ? 'any' : accessMode,
    });
  };

  const selectedLabels = selected.map(getAccessTokenLabel);
  const summaryText =
    selected.length === 0
      ? 'Semua akses'
      : selected.length === 1
        ? selectedLabels[0]
        : `${selectedLabels[0]} +${selected.length - 1}`;

  return (
    <div
      ref={rootRef}
      className={`adv-field adv-field-access${menuOpen ? ' is-open' : ''}`}
    >
      <span className="adv-label" id="access-filter-label">
        Akses / Badge
      </span>
      <button
        type="button"
        className={`ctl-select access-trigger${selected.length > 0 ? ' has-value' : ''}`}
        aria-labelledby="access-filter-label"
        aria-haspopup="listbox"
        aria-expanded={menuOpen}
        title={selectedLabels.length > 0 ? selectedLabels.join(', ') : 'Semua akses'}
        onClick={() => setMenuOpen((prev) => !prev)}
      >
        <span className="access-trigger-text">{summaryText}</span>
        <ChevronDown
          className={`ico-sm access-caret${menuOpen ? ' is-open' : ''}`}
          strokeWidth={1.75}
          aria-hidden="true"
        />
      </button>
      <span className="adv-hint">Gamepass, limited, atau tag in-game</span>

      {menuOpen && (
        <div className="access-popover">
          <div className="access-pop-head">
            {selected.length >= 2 ? (
              <div className="access-mode-seg" role="group" aria-label="Mode filter akses">
                <button
                  type="button"
                  className={`access-mode-btn${accessMode === 'any' ? ' is-active' : ''}`}
                  aria-pressed={accessMode === 'any'}
                  onClick={() => onChange({ accessMode: 'any' })}
                >
                  Salah satu
                </button>
                <button
                  type="button"
                  className={`access-mode-btn${accessMode === 'all' ? ' is-active' : ''}`}
                  aria-pressed={accessMode === 'all'}
                  onClick={() => onChange({ accessMode: 'all' })}
                >
                  Semua
                </button>
              </div>
            ) : (
              <span className="access-pop-hint">Pilih satu atau lebih</span>
            )}
            {selected.length > 0 && (
              <button
                type="button"
                className="access-pop-clear"
                onClick={() => onChange({ access: [], accessMode: 'any' })}
              >
                Reset
              </button>
            )}
          </div>

          {accessMode === 'all' && selected.includes('none') && selected.length >= 2 && (
            <p className="access-pop-note">
              Standar tidak memiliki badge lain. Ubah ke Salah satu.
            </p>
          )}

          <div
            className="access-pop-list"
            role="listbox"
            aria-multiselectable="true"
            aria-labelledby="access-filter-label"
          >
            {canonicalTokens.map((token) => {
              const isSelected = selected.includes(token);
              const count = counts.get(token) ?? 0;
              const optTitle =
                token === 'NewCar'
                  ? 'Label baru dari game (tidak tampil sebagai badge NEW web)'
                  : token === 'none'
                    ? 'Tanpa gamepass / akses khusus'
                    : undefined;
              return (
                <button
                  key={token}
                  type="button"
                  role="option"
                  aria-selected={isSelected}
                  className={`access-opt${isSelected ? ' is-selected' : ''}`}
                  title={optTitle}
                  onClick={() => toggleToken(token)}
                >
                  <span className="access-check" aria-hidden="true">
                    {isSelected && <Check size={12} strokeWidth={2.5} />}
                  </span>
                  <span className="access-opt-label">
                    {getAccessTokenLabel(token)}
                    {token === 'NewCar' && (
                      <span className="adv-opt-sub">Tidak tampil di kartu</span>
                    )}
                    {token === 'none' && (
                      <span className="adv-opt-sub">Tanpa gamepass / akses khusus</span>
                    )}
                  </span>
                  <span className="access-opt-count tabular">{formatNumber(count)}</span>
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

function useIsMobileDrawer() {
  const [isMobile, setIsMobile] = useState(() =>
    typeof window !== 'undefined' ? window.innerWidth < 860 : false,
  );

  useEffect(() => {
    const mq = window.matchMedia('(max-width: 859px)');
    const sync = () => setIsMobile(mq.matches);
    sync();
    mq.addEventListener('change', sync);
    return () => mq.removeEventListener('change', sync);
  }, []);

  return isMobile;
}

export function FilterSheet({
  open,
  onClose,
  filters,
  catalog,
  onChange,
  onReset,
  triggerRef,
}: FilterSheetProps) {
  const isMobile = useIsMobileDrawer();

  useEffect(() => {
    if (!open || !isMobile) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
        triggerRef.current?.focus();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [open, isMobile, onClose, triggerRef]);

  if (!open) return null;

  const fields = (
    <>
      <label className="adv-field">
        <span className="adv-label">Dealership</span>
        <select
          className="ctl-select"
          value={filters.dealer}
          onChange={(e) => onChange({ dealer: e.target.value })}
        >
          <option value="">Semua dealership</option>
          {catalog.dealers.map((dealer) => (
            <option key={dealer} value={dealer}>
              {dealer}
            </option>
          ))}
        </select>
      </label>

      <label className="adv-field">
        <span className="adv-label">Bahan bakar</span>
        <select
          className="ctl-select"
          value={filters.fuel}
          onChange={(e) => onChange({ fuel: e.target.value })}
        >
          <option value="">Semua BBM</option>
          {catalog.fuels.map((fuel) => (
            <option key={fuel} value={fuel}>
              {fuel}
            </option>
          ))}
        </select>
      </label>

      <label className="adv-field">
        <span className="adv-label">Aspirasi</span>
        <select
          className="ctl-select"
          value={filters.asp}
          onChange={(e) => onChange({ asp: e.target.value })}
        >
          <option value="">Semua aspirasi</option>
          {catalog.aspirations.map((asp) => (
            <option key={asp} value={asp}>
              {asp}
            </option>
          ))}
        </select>
      </label>

      <label className="adv-field">
        <span className="adv-label">Kursi</span>
        <select
          className="ctl-select"
          value={filters.seat}
          onChange={(e) => onChange({ seat: e.target.value })}
        >
          <option value="">Semua kursi</option>
          {catalog.seats.map((seat) => (
            <option key={seat} value={seat}>
              {seat} kursi
            </option>
          ))}
        </select>
      </label>

      <AccessMultiSelect
        catalog={catalog}
        selected={filters.access}
        accessMode={filters.accessMode}
        isMobile={isMobile}
        onChange={onChange}
      />

      <label className="adv-field">
        <span className="adv-label">Bodykit</span>
        <select
          className="ctl-select"
          value={filters.bodykit}
          onChange={(e) => onChange({ bodykit: e.target.value })}
        >
          <option value="">Semua</option>
          <option value="any">Ada Bodykit</option>
          {Object.entries(BODYKIT_LABELS).map(([k, lbl]) => (
            <option key={k} value={k}>
              {lbl}
            </option>
          ))}
        </select>
        <span className="adv-hint">Mendukung modif bumper, roof, skirt, dll</span>
      </label>

      <label className="adv-field">
        <span className="adv-label">Plat / Kelas</span>
        <select
          className="ctl-select"
          value={filters.plate}
          onChange={(e) => onChange({ plate: e.target.value })}
        >
          <option value="">Semua</option>
          {Object.entries(PLATE_LABELS).map(([k, lbl]) => (
            <option key={k} value={k}>
              {lbl}
            </option>
          ))}
          {Object.entries(CLASS_LABELS).map(([k, lbl]) => (
            <option key={k} value={k}>
              {lbl}
            </option>
          ))}
        </select>
        <span className="adv-hint">Support plat khusus atau kategori bus/big vehicle</span>
      </label>

      <label className="adv-field">
        <span className="adv-label">Status</span>
        <select
          className="ctl-select"
          value={filters.status}
          onChange={(e) => onChange({ status: e.target.value as FilterState['status'] })}
        >
          <option value="">Semua status</option>
          <option value="2">Baru masuk web (7 hari)</option>
          <option value="3">Baru diperbarui (7 hari)</option>
          <option value="4">Unobtainable / Hidden</option>
        </select>
        <span className="adv-hint">Status deteksi otomatis di web &amp; ketersediaan</span>
      </label>

      <label className="adv-field">
        <span className="adv-label">Tahun min</span>
        <input
          className="ctl-input"
          type="number"
          inputMode="numeric"
          min={1900}
          max={2099}
          placeholder="2010"
          value={filters.yMin}
          onChange={(e) => onChange({ yMin: e.target.value })}
        />
      </label>

      <label className="adv-field">
        <span className="adv-label">Tahun maks</span>
        <input
          className="ctl-input"
          type="number"
          inputMode="numeric"
          min={1900}
          max={2099}
          placeholder="2026"
          value={filters.yMax}
          onChange={(e) => onChange({ yMax: e.target.value })}
        />
      </label>

      <label className="adv-field">
        <span className="adv-label">Harga min (jt)</span>
        <input
          className="ctl-input"
          type="number"
          inputMode="numeric"
          min={0}
          placeholder="100 (= Rp 100 jt)"
          value={filters.cMin}
          onChange={(e) => onChange({ cMin: e.target.value })}
        />
      </label>

      <label className="adv-field">
        <span className="adv-label">Harga maks (jt)</span>
        <input
          className="ctl-input"
          type="number"
          inputMode="numeric"
          min={0}
          placeholder="5000 (= Rp 5 M)"
          value={filters.cMax}
          onChange={(e) => onChange({ cMax: e.target.value })}
        />
      </label>

      <label className="adv-field">
        <span className="adv-label">Min HP</span>
        <input
          className="ctl-input"
          type="number"
          inputMode="numeric"
          min={0}
          placeholder="200"
          value={filters.hpMin}
          onChange={(e) => onChange({ hpMin: e.target.value })}
        />
      </label>

      <label className="adv-field">
        <span className="adv-label">Min km/h</span>
        <input
          className="ctl-input"
          type="number"
          inputMode="numeric"
          min={0}
          placeholder="250"
          value={filters.spMin}
          onChange={(e) => onChange({ spMin: e.target.value })}
        />
      </label>
    </>
  );

  if (isMobile) {
    return createPortal(
      <>
        <div
          className="drawer-backdrop"
          onClick={() => {
            onClose();
            triggerRef.current?.focus();
          }}
          aria-hidden="true"
        />
        <div
          id="adv-filters"
          className="drawer-sheet"
          role="dialog"
          aria-modal="true"
          aria-label="Filter mobil"
        >
          <div className="drawer-head">
            <h2 className="drawer-title">Filter</h2>
            <button
              className="btn btn-quiet btn-sq"
              type="button"
              onClick={() => {
                onClose();
                triggerRef.current?.focus();
              }}
              aria-label="Tutup filter"
            >
              <X className="ico" strokeWidth={1.75} aria-hidden="true" />
            </button>
          </div>
          <div className="drawer-body">{fields}</div>
          <div className="drawer-foot">
            <button className="btn btn-quiet" type="button" onClick={onReset}>
              Reset
            </button>
            <button
              className="btn btn-primary"
              type="button"
              onClick={() => {
                onClose();
                triggerRef.current?.focus();
              }}
            >
              Terapkan
            </button>
          </div>
        </div>
      </>,
      document.body,
    );
  }

  return (
    <div id="adv-filters" className="adv-panel">
      <div className="adv-grid">
        {fields}
        <div className="adv-reset-cell">
          <button className="btn btn-quiet" type="button" onClick={onReset}>
            Reset filter
          </button>
        </div>
      </div>
    </div>
  );
}
