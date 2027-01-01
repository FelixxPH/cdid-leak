export type SortKey =
  | 'cost:-1'
  | 'cost:1'
  | 'year:-1'
  | 'year:1'
  | 'added:-1'
  | 'updated:-1'
  | 'hp:-1'
  | 'hp:1'
  | 'speed:-1'
  | 'speed:1'
  | 'brake:-1'
  | 'seat:-1'
  | 'name:1'
  | 'name:-1';

export type ViewMode = 'browse' | 'all';

export interface FilterState {
  q: string;
  dealer: string;
  fuel: string;
  asp: string;
  seat: string;
  access: string[];
  accessMode: 'any' | 'all';
  bodykit: string;
  plate: string;
  status: '' | '2' | '3' | '4';
  yMin: string;
  yMax: string;
  cMin: string;
  cMax: string;
  hpMin: string;
  spMin: string;
  sort: SortKey;
}

export const DEFAULT_FILTERS: FilterState = {
  q: '',
  dealer: '',
  fuel: '',
  asp: '',
  seat: '',
  access: [],
  accessMode: 'any',
  bodykit: '',
  plate: '',
  status: '',
  yMin: '',
  yMax: '',
  cMin: '',
  cMax: '',
  hpMin: '',
  spMin: '',
  sort: 'cost:-1',
};

export interface CarSummary {
  slug: string;
  key: string;
  name: string;
  dealer: string;
  asp: string;
  fuel: string;
  engine: string;
  year: number | null;
  cost: number | null;
  hp: number | null;
  speed: number | null;
  brake: number | null;
  seat: number | null;
  unob: boolean;
  imgId: string | null;
  added: number;
  updated: number;
  passes: string[];
  bodykits: string[];
  plates: string[];
  classes: string[];
  inLimitedList: boolean;
  find: string;
}

export interface CarChange {
  field: string;
  old: unknown;
  new: unknown;
}

export interface CarBoxDrop {
  box: string;
  tier: string;
  tierChance: number;
  effChance: number;
  itemChance: number;
}

export interface CarExtra {
  tuning?: string[];
  noMod?: boolean;
  fuels?: string[];
  passes?: string[];
  bodykits?: string[];
  plates?: string[];
  classes?: string[];
  inLimitedList?: boolean;
  boxes?: CarBoxDrop[];
  odometer?: [number, number];
  limitedStock?: 'new' | 'archive';
}

export interface CarDetail {
  rimId: string | null;
  props: Record<string, unknown>;
  updatedAt?: number;
  changes?: CarChange[];
  extra?: CarExtra;
}

export interface GachaItem {
  type: string;
  name: string;
  displayName: string;
  imgId: string | null;
  chance: number;
  slug?: string;
  added?: number;
  updated?: number;
}

export interface GachaTier {
  name: string;
  color: string;
  chance: number;
  effChance: number;
  items: GachaItem[];
}

export interface GachaBox {
  id: string;
  totalItems: number;
  added?: number;
  updated?: number;
  tiers: GachaTier[];
}

export interface JobEntry {
  key: string;
  name: string;
  salary: number;
  added?: number;
  updated?: number;
  changes?: CarChange[];
}

export interface MinigameRewardTier {
  WIN_CASH_REWARD?: number;
  DRAW_CASH_REWARD?: number;
  LOSE_CASH_REWARD?: number;
  WIN_POINT_REWARD?: number;
  DRAW_POINT_REWARD?: number;
  LOSE_POINT_REWARD?: number;
}

export interface MinigameData {
  SETTINGS?: Record<string, number>;
  Reward?: {
    PublicServer?: MinigameRewardTier;
    PrivateServer?: MinigameRewardTier;
  };
  added?: number;
  updated?: number;
  changes?: CarChange[];
}

export interface ProductGamepass {
  key: string;
  id: number;
  name: string;
  price: number;
  description: string;
  imgId: string | null;
  added?: number;
  updated?: number;
  changes?: CarChange[];
}

export interface ProductCurrency {
  key: string;
  id: number;
  name: string;
  amount: number;
  price: number;
  ratePerRobux: number;
  added?: number;
  updated?: number;
  changes?: CarChange[];
}

export interface ProductBox {
  key: string;
  id: number;
  name: string;
  gachaType: string;
  price: number;
  imgId: string | null;
  added?: number;
  updated?: number;
  changes?: CarChange[];
}

export interface CarPackCar {
  key: string;
  slug?: string | null;
}

export interface CarPackData {
  productId?: number;
  ends: number;
  priceBefore: number;
  ownedShare: number;
  cars: CarPackCar[];
  added?: number;
  updated?: number;
  changes?: CarChange[];
}

export interface LimitedStockEntry {
  key: string;
  slug?: string | null;
  stock: number;
  added?: number;
  updated?: number;
  changes?: CarChange[];
}

export interface RimEntry {
  name: string;
  assetId: string | null;
  imgId: string | null;
  usedByCount: number;
  added?: number;
  updated?: number;
}

export type EventAssetCategory =
  | 'event'
  | 'minigameMap'
  | 'rpTool'
  | 'emote'
  | 'npcVehicle'
  | 'plane'
  | 'sound';

export interface EventAssetEntry {
  category: EventAssetCategory;
  key: string;
  name: string;
  detail: string;
  assetId?: string | null;
  added?: number;
  updated?: number;
  changes?: CarChange[];
}

export interface UpdatedCarLeakEntry {
  slug: string;
  updated: number;
  changes: CarChange[];
}

export interface RemovedCarEntry {
  key: string;
  name: string;
  dealer: string;
  removedAt: number;
}

export interface LeakSummary {
  newCars: string[];
  updatedCars: UpdatedCarLeakEntry[];
  removedCars: RemovedCarEntry[];
  hiddenCars: string[];
}

export interface OdometerEntry {
  dealer: string;
  min: number;
  max: number;
}

export interface HornsData {
  hornPack?: number[];
  busHorn?: number[];
}

export interface GameData {
  meta: {
    updatedMs: number;
    dumpedAt: number;
    placeId?: number;
    gameId?: number;
    placeVersion?: number;
    newBoxCount?: number;
    updatedBoxCount?: number;
    newRimCount?: number;
    updatedRimCount?: number;
    newAssetCount?: number;
    updatedAssetCount?: number;
    newProductCount?: number;
    updatedProductCount?: number;
    newJobCount?: number;
    updatedJobCount?: number;
    removedCarCount?: number;
  };
  gacha: {
    meta: Record<string, number | string>;
    boxes: GachaBox[];
  };
  vehiclePrices: Record<string, number>;
  fuelPrices: Record<string, number>;
  odometer?: OdometerEntry[];
  horns?: HornsData;
  jobs: {
    multiplier: number;
    gamepassBonus: number;
    list: JobEntry[];
  };
  minigame: MinigameData;
  products: {
    gamepass: ProductGamepass[];
    currency: ProductCurrency[];
    box: ProductBox[];
  };
  carPack: CarPackData | null;
  limitedStock: {
    new: LimitedStockEntry[];
    archive: LimitedStockEntry[];
  };
  rims?: RimEntry[];
  eventAssets?: EventAssetEntry[];
  leaks?: LeakSummary;
}

export interface CatalogMeta {
  updatedMs: number;
  total: number;
  newCount?: number;
  updatedCount?: number;
  lastActivityAt?: number;
}

export interface CatalogData {
  meta: CatalogMeta;
  cars: CarSummary[];
  slugMap: Map<string, CarSummary>;
  keyToSlug: Map<string, string>;
  dealerGroups: Map<string, CarSummary[]>;
  dealers: string[];
  fuels: string[];
  aspirations: string[];
  seats: string[];
  accesses: string[];
  bodykits: string[];
  plates: string[];
}

export type IndexRow = [
  slug: string,
  key: string,
  name: string,
  dealerIdx: number,
  aspIdx: number,
  fuelIdx: number,
  engIdx: number,
  year: number | null,
  cost: number | null,
  hp: number | null,
  speed: number | null,
  brake: number | null,
  seat: number | null,
  unobFlag: number,
  imgId: string | null,
  added: number,
  updated?: number,
  passIdxs?: number[],
  bodykitIdxs?: number[],
  plateIdxs?: number[],
  classIdxs?: number[],
  inLimitedListFlag?: number,
];

export interface RawIndexPayload {
  meta?: CatalogMeta;
  d: string[];
  a: string[];
  f: string[];
  e: string[];
  p?: string[];
  bk?: string[];
  pl?: string[];
  vc?: string[];
  r: IndexRow[];
}
