import { X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { getPassLabel } from '../lib/format';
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

      <label className="adv-field">
        <span className="adv-label">Akses / Badge</span>
        <select
          className="ctl-select"
          value={filters.access}
          onChange={(e) => onChange({ access: e.target.value })}
        >
          <option value="">Semua akses</option>
          {catalog.accesses.map((access) => (
            <option key={access} value={access}>
              {getPassLabel(access)}
            </option>
          ))}
          <option value="none">Standar (tanpa badge)</option>
        </select>
      </label>

      <label className="adv-field">
        <span className="adv-label">Status</span>
        <select
          className="ctl-select"
          value={filters.status}
          onChange={(e) => onChange({ status: e.target.value as FilterState['status'] })}
        >
          <option value="">Semua status</option>
          <option value="2">Baru (7 hari)</option>
          <option value="3">Baru diperbarui</option>
        </select>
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
          placeholder="100"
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
          placeholder="5000"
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
