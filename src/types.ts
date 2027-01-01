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
  status: '' | '2' | '3';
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
}

export interface ProductGamepass {
  key: string;
  id: number;
  name: string;
  price: number;
  description: string;
  imgId: string | null;
}

export interface ProductCurrency {
  key: string;
  id: number;
  name: string;
  amount: number;
  price: number;
  ratePerRobux: number;
}

export interface ProductBox {
  key: string;
  id: number;
  name: string;
  gachaType: string;
  price: number;
  imgId: string | null;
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
}

export interface LimitedStockEntry {
  key: string;
  slug?: string | null;
  stock: number;
}

export interface GameData {
  meta: {
    updatedMs: number;
    dumpedAt: number;
    newBoxCount?: number;
    updatedBoxCount?: number;
  };
  gacha: {
    meta: Record<string, number | string>;
    boxes: GachaBox[];
  };
  vehiclePrices: Record<string, number>;
  fuelPrices: Record<string, number>;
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
];

export interface RawIndexPayload {
  meta?: CatalogMeta;
  d: string[];
  a: string[];
  f: string[];
  e: string[];
  p?: string[];
  r: IndexRow[];
}
