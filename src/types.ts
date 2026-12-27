export type SortKey =
  | 'cost:-1'
  | 'cost:1'
  | 'year:-1'
  | 'year:1'
  | 'added:-1'
  | 'added:1'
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
  status: '' | '0' | '1' | '2';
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
  find: string;
}

export interface CarDetail {
  rimId: string | null;
  props: Record<string, unknown>;
}

export interface CatalogMeta {
  updatedMs: number;
  total: number;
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
];

export interface RawIndexPayload {
  meta?: CatalogMeta;
  d: string[];
  a: string[];
  f: string[];
  e: string[];
  r: IndexRow[];
}
