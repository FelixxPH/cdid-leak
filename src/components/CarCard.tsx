import { Gauge, Zap, Image as ImageIcon } from 'lucide-react';
import { type CSSProperties, useState } from 'react';
import { Link } from 'react-router-dom';
import { prefetchCarDetail } from '../lib/catalog';
import {
  formatNumber,
  formatRupiah,
  formatTopSpeed,
  getPassBadgeClass,
  getPassLabel,
  isNewCar,
  isUpdatedCar,
} from '../lib/format';
import { loadCarDetailPage } from '../lib/prefetch';
import type { CarSummary } from '../types';

interface CarCardProps {
  car: CarSummary;
  index?: number;
}

export function CarCard({ car, index = 0 }: CarCardProps) {
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);
  const isNew = isNewCar(car.added);
  const isUpdated = isUpdatedCar(car.updated);
  const isExclusive = car.passes.includes('ExclusiveCar');
  const isLimited = car.passes.includes('LimitedCar');
  const accessBadges = car.passes.filter(
    (p) => p !== 'LimitedCar' && p !== 'ExclusiveCar' && p !== 'NewCar',
  );
  const cardClass = [
    'card',
    isExclusive ? 'card-exclusive' : isLimited ? 'card-limited' : '',
  ]
    .filter(Boolean)
    .join(' ');
  const price = formatRupiah(car.cost);
  const handlePrefetch = () => {
    void loadCarDetailPage();
    prefetchCarDetail(car.slug);
  };

  return (
    <div
      className="card-slot card-enter"
      style={{ '--i': Math.min(index, 8) } as CSSProperties}
    >
      <Link
        className={cardClass}
        to={`/car/${car.slug}`}
        onMouseEnter={handlePrefetch}
        onFocus={handlePrefetch}
      >
        <div className="card-media">
          <div className="badge-stack">
            {isNew && <span className="badge-new" title="Baru masuk web">NEW</span>}
            {isUpdated && <span className="badge-updated" title="Baru diperbarui di web">UPDATED</span>}
            {accessBadges.map((passKey) => (
              <span key={passKey} className={getPassBadgeClass(passKey)}>
                {getPassLabel(passKey).toUpperCase()}
              </span>
            ))}
          </div>
          {(!car.imgId || !loaded || failed) && (
            <span className="ph-wrap" aria-hidden="true">
              <ImageIcon size={22} strokeWidth={1.4} />
            </span>
          )}
          {car.imgId && !failed && (
            <img
              src={`/assets/${car.imgId}.webp`}
              alt={car.name}
              width={240}
              height={150}
              loading="lazy"
              decoding="async"
              className={loaded ? 'is-loaded' : undefined}
              onLoad={() => setLoaded(true)}
              onError={() => setFailed(true)}
            />
          )}
        </div>
        <div className="card-body">
          <span className="dealer">{car.dealer}</span>
          <span className="card-name" title={car.name}>
            {car.name}
          </span>
          <span className="card-cost" data-long={price.length > 20 || undefined}>{price}</span>
          <span className="card-meta">
            <span><Zap size={14} aria-hidden="true" />{formatNumber(car.hp, '', ' HP')}</span>
            <span><Gauge size={14} aria-hidden="true" />{formatTopSpeed(car.speed, car.hp)}</span>
          </span>
        </div>
      </Link>
    </div>
  );
}
