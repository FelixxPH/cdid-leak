import { getBucketId } from './format';
import type { CarDetail, CarSummary, CatalogData, GameData, RawIndexPayload } from '../types';

let catalogPromise: Promise<CatalogData> | null = null;
let cachedCatalog: CatalogData | null = null;
let gameDataPromise: Promise<GameData | null> | null = null;
let cachedGameData: GameData | null = null;
const bucketCache = new Map<string, Promise<Record<string, CarDetail>>>();

function parseCatalog(idx: RawIndexPayload): CatalogData {
  const dealersRaw = idx.d ?? [];
  const aspsRaw = idx.a ?? [];
  const fuelsRaw = idx.f ?? [];
  const enginesRaw = idx.e ?? [];

  const dealerSet = new Set<string>();
  const aspSet = new Set<string>();
  const fuelSet = new Set<string>();
  const seatSet = new Set<number>();
  let hasBigSeat = false;

  const slugMap = new Map<string, CarSummary>();
  const keyToSlug = new Map<string, string>();
  const dealerGroups = new Map<string, CarSummary[]>();

  const cars: CarSummary[] = (idx.r ?? []).map((row) => {
    const slug = row[0];
    const key = row[1];
    const name = row[2];
    const dealer = dealersRaw[row[3]] ?? '-';
    const asp = aspsRaw[row[4]] ?? 'N/A';
    const fuel = fuelsRaw[row[5]] ?? '-';
    const engine = enginesRaw[row[6]] ?? '-';
    const year = row[7];
    const cost = row[8];
    const hp = row[9];
    const speed = row[10];
    const brake = row[11];
    const seat = row[12];
    const unob = row[13] === 1;
    const imgId = row[14] || null;
    const added = row[15] || 0;
    const updated = row[16] || 0;

    if (dealer !== '-') dealerSet.add(dealer);
    if (asp) aspSet.add(asp);
    if (fuel !== '-') fuelSet.add(fuel);
    if (seat !== null) {
      if (seat >= 8) hasBigSeat = true;
      else if (seat > 0) seatSet.add(seat);
    }

    const car: CarSummary = {
      slug,
      key,
      name,
      dealer,
      asp,
      fuel,
      engine,
      year,
      cost,
      hp,
      speed,
      brake,
      seat,
      unob,
      imgId,
      added,
      updated,
      find: `${key} ${name} ${dealer} ${fuel} ${engine} ${asp} ${year ?? ''}`.toLowerCase(),
    };

    slugMap.set(slug, car);
    keyToSlug.set(key.toLowerCase(), slug);
    keyToSlug.set(slug.toLowerCase(), slug);

    if (dealer !== '-') {
      const group = dealerGroups.get(dealer);
      if (group) group.push(car);
      else dealerGroups.set(dealer, [car]);
    }

    return car;
  });

  for (const group of dealerGroups.values()) {
    group.sort((a, b) => Number(a.cost === null) - Number(b.cost === null) || (b.cost ?? 0) - (a.cost ?? 0));
  }

  const seats = Array.from(seatSet)
    .sort((a, b) => a - b)
    .map(String);
  if (hasBigSeat) seats.push('8+');

  return {
    meta: idx.meta ?? { updatedMs: Date.now(), total: cars.length },
    cars,
    slugMap,
    keyToSlug,
    dealerGroups,
    dealers: Array.from(dealerSet).sort(),
    fuels: Array.from(fuelSet).sort(),
    aspirations: Array.from(aspSet).sort(),
    seats,
  };
}

export function getCachedCatalog(): CatalogData | null {
  return cachedCatalog;
}

export function loadCatalog(forceRetry = false): Promise<CatalogData> {
  if (forceRetry) {
    catalogPromise = null;
    cachedCatalog = null;
  }
  if (!catalogPromise) {
    catalogPromise = fetch('/data/idx.json', { cache: 'no-cache' })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<RawIndexPayload>;
      })
      .then((raw) => {
        const parsed = parseCatalog(raw);
        cachedCatalog = parsed;
        return parsed;
      })
      .catch((err) => {
        catalogPromise = null;
        throw err;
      });
  }
  return catalogPromise;
}

function loadBucket(bucketId: string): Promise<Record<string, CarDetail>> {
  const existing = bucketCache.get(bucketId);
  if (existing) return existing;

  const version = cachedCatalog?.meta.updatedMs ?? '';
  const url = version ? `/data/b/${bucketId}.json?v=${version}` : `/data/b/${bucketId}.json`;
  const promise = fetch(url)
    .then((res) => {
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return res.json() as Promise<Record<string, CarDetail>>;
    })
    .catch((err) => {
      bucketCache.delete(bucketId);
      throw err;
    });

  bucketCache.set(bucketId, promise);
  return promise;
}

export async function loadCarDetail(slug: string): Promise<CarDetail | null> {
  const bucket = await loadBucket(getBucketId(slug));
  return bucket[slug] ?? null;
}

export function prefetchCarDetail(slug: string): void {
  void loadBucket(getBucketId(slug)).catch(() => {
    // Prefetch failures are ignored; navigation handles error display.
  });
}

export function getCachedGameData(): GameData | null {
  return cachedGameData;
}

export function loadGameData(forceRetry = false): Promise<GameData | null> {
  if (forceRetry) {
    gameDataPromise = null;
    cachedGameData = null;
  }
  if (!gameDataPromise) {
    gameDataPromise = fetch('/data/game.json', { cache: 'no-cache' })
      .then((res) => {
        if (res.status === 404) return null;
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<GameData>;
      })
      .then((data) => {
        cachedGameData = data;
        return data;
      })
      .catch(() => {
        gameDataPromise = null;
        return null;
      });
  }
  return gameDataPromise;
}
