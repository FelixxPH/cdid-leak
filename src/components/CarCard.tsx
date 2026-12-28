import { m } from 'framer-motion';
import { Image as ImageIcon } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { prefetchCarDetail } from '../lib/catalog';
import { formatNumber, formatRupiah, isNewCar, isUpdatedCar } from '../lib/format';
import type { CarSummary } from '../types';

interface CarCardProps {
  car: CarSummary;
  index?: number;
}

const EASE = [0.16, 1, 0.3, 1] as const;

export function CarCard({ car, index = 0 }: CarCardProps) {
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);
  const isNew = isNewCar(car.added);
  const isUpdated = isUpdatedCar(car.updated);
  const metaParts = [car.dealer, formatNumber(car.hp, '', ' HP'), formatNumber(car.speed, '', ' km/h')];
  if (car.unob) metaParts.push('Unobtainable');
  const metaText = metaParts.join(' · ');

  return (
    <m.div
      className="card-slot"
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.28, delay: Math.min(index, 8) * 0.025, ease: EASE }}
    >
      <Link
        className="card"
        to={`/car/${car.slug}/`}
        onMouseEnter={() => prefetchCarDetail(car.slug)}
        onFocus={() => prefetchCarDetail(car.slug)}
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
    </m.div>
  );
}
