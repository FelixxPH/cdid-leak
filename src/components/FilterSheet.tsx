import { AnimatePresence, m } from 'framer-motion';
import { X } from 'lucide-react';
import { useEffect, useState } from 'react';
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

const EASE = [0.16, 1, 0.3, 1] as const;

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
        <span className="adv-label">Status</span>
        <select
          className="ctl-select"
          value={filters.status}
          onChange={(e) => onChange({ status: e.target.value as FilterState['status'] })}
        >
          <option value="">Semua status</option>
          <option value="0">Obtainable</option>
          <option value="1">Unobtainable</option>
          <option value="2">Baru (3 hari)</option>
          <option value="3">Diperbarui (3 hari)</option>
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
          placeholder="Contoh: 2010"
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
          placeholder="Contoh: 2026"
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
          placeholder="Contoh: 100"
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
          placeholder="Contoh: 5000"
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
          placeholder="Contoh: 200"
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
          placeholder="Contoh: 250"
          value={filters.spMin}
          onChange={(e) => onChange({ spMin: e.target.value })}
        />
      </label>
    </>
  );

  if (isMobile) {
    return (
      <AnimatePresence>
        {open && (
          <>
            <m.div
              className="drawer-backdrop"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.18 }}
              onClick={() => {
                onClose();
                triggerRef.current?.focus();
              }}
              aria-hidden="true"
            />
            <m.div
              id="adv-filters"
              className="drawer-sheet"
              role="dialog"
              aria-modal="true"
              aria-label="Filter mobil"
              initial={{ y: '100%' }}
              animate={{ y: 0 }}
              exit={{ y: '100%' }}
              transition={{ duration: 0.28, ease: EASE }}
            >
              <div className="drawer-head">
                <h2 className="drawer-title">Filter mobil</h2>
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
                <button
                  className="btn btn-quiet"
                  type="button"
                  onClick={onReset}
                >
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
            </m.div>
          </>
        )}
      </AnimatePresence>
    );
  }

  return (
    <AnimatePresence initial={false}>
      {open && (
        <m.div
          id="adv-filters"
          className="adv-panel"
          initial={{ opacity: 0, height: 0 }}
          animate={{ opacity: 1, height: 'auto' }}
          exit={{ opacity: 0, height: 0 }}
          transition={{ duration: 0.22, ease: EASE }}
        >
          <div className="adv-grid">
            {fields}
            <div className="adv-reset-cell">
              <button className="btn btn-quiet" type="button" onClick={onReset}>
                Reset filter
              </button>
            </div>
          </div>
        </m.div>
      )}
    </AnimatePresence>
  );
}
