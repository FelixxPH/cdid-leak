import { Image as ImageIcon } from 'lucide-react';
import { type CSSProperties, useState } from 'react';
import { Link } from 'react-router-dom';
import { prefetchCarDetail } from '../lib/catalog';
import { formatNumber, formatRupiah, isNewCar, isUpdatedCar } from '../lib/format';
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
  const metaParts = [car.dealer, formatNumber(car.hp, '', ' HP'), formatNumber(car.speed, '', ' km/h')];
  if (car.unob) metaParts.push('Unobtainable');
  const metaText = metaParts.join(' · ');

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
        className="card"
        to={`/car/${car.slug}/`}
        onMouseEnter={handlePrefetch}
        onFocus={handlePrefetch}
      >
        <div className="card-media">
          {(isNew || isUpdated) && (
            <div className="badge-stack">
              {isNew && <span className="badge-new">NEW</span>}
              {isUpdated && <span className="badge-updated">UPDATED</span>}
            </div>
          )}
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
          <span className="card-name" title={car.name}>
            {car.name}
          </span>
          <span className="card-cost">{formatRupiah(car.cost)}</span>
          <span className="card-meta" title={metaText}>
            {metaText}
          </span>
        </div>
      </Link>
    </div>
  );
}
