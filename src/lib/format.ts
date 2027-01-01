const NEW_TTL_MS = 7 * 86400 * 1000;
const UPDATED_TTL_MS = 7 * 86400 * 1000;
const nf = new Intl.NumberFormat('id-ID');
const RE_ASSET_ID = /(\d{5,})/;

export const SITE_URL = 'https://lixlabs.id';
export const DISCORD_URL = 'https://l.lixlabs.id/discord';

export const PASS_LABELS: Record<string, string> = {
  ExclusiveCar: 'Exclusive',
  LimitedCar: 'Limited',
  LuxuryCar: 'Luxury Pass',
  RareImportCar: 'Rare Imports',
  RetroCar: 'Retro Pass',
  EmergencyCar: 'Emergency',
  NewCar: 'Tag New In-Game',
};

export const PASS_ORDER = [
  'ExclusiveCar',
  'LimitedCar',
  'LuxuryCar',
  'RareImportCar',
  'RetroCar',
  'EmergencyCar',
  'NewCar',
] as const;

export function getPassLabel(passKey: string): string {
  return PASS_LABELS[passKey] ?? passKey;
}

export function getVisiblePasses(passes: string[]): string[] {
  return passes.filter((p) => p !== 'NewCar');
}

export function getPassBadgeClass(passKey: string): string {
  switch (passKey) {
    case 'ExclusiveCar':
      return 'badge-pass badge-pass-exclusive';
    case 'LimitedCar':
      return 'badge-pass badge-pass-limited';
    case 'LuxuryCar':
      return 'badge-pass badge-pass-luxury';
    case 'RareImportCar':
      return 'badge-pass badge-pass-rare';
    case 'RetroCar':
      return 'badge-pass badge-pass-retro';
    case 'EmergencyCar':
      return 'badge-pass badge-pass-emergency';
    case 'NewCar':
      return 'badge-pass badge-pass-new';
    default:
      return 'badge-pass';
  }
}

export function isNewAccessCar(passes: string[]): boolean {
  return passes.includes('NewCar');
}

export function isNewBox(addedUnixSec?: number): boolean {
  return typeof addedUnixSec === 'number' && addedUnixSec > 0 && Date.now() - addedUnixSec * 1000 < NEW_TTL_MS;
}

export function isUpdatedBox(updatedUnixSec?: number): boolean {
  return typeof updatedUnixSec === 'number' && updatedUnixSec > 0 && Date.now() - updatedUnixSec * 1000 < UPDATED_TTL_MS;
}

export const BODYKIT_LABELS: Record<string, string> = {
  frontBumper: 'Front Bumper',
  rearBumper: 'Rear Bumper',
  sideSkirt: 'Side Skirt',
  roof: 'Roof',
  additional: 'Additional',
};

export const PLATE_LABELS: Record<string, string> = {
  red: 'Plat Merah',
  dinas: 'Plat Dinas',
  yellow: 'Plat Kuning',
};

export const CLASS_LABELS: Record<string, string> = {
  bus: 'Bus',
  bigVehicle: 'Big Vehicle',
};

export function isNewItem(addedUnixSec?: number): boolean {
  return typeof addedUnixSec === 'number' && addedUnixSec > 0 && Date.now() - addedUnixSec * 1000 < NEW_TTL_MS;
}

export function isUpdatedItem(updatedUnixSec?: number): boolean {
  return typeof updatedUnixSec === 'number' && updatedUnixSec > 0 && Date.now() - updatedUnixSec * 1000 < UPDATED_TTL_MS;
}

export function formatCountdown(endUnixSec: number): string {
  if (!Number.isFinite(endUnixSec) || endUnixSec <= 0) return '-';
  const diffSec = Math.floor(endUnixSec - Date.now() / 1000);
  if (diffSec <= 0) return 'Berakhir';
  const days = Math.floor(diffSec / 86400);
  const hours = Math.floor((diffSec % 86400) / 3600);
  const mins = Math.floor((diffSec % 3600) / 60);
  if (days > 0) return `${days}h ${hours}j ${mins}m`;
  if (hours > 0) return `${hours}j ${mins}m`;
  return `${mins}m`;
}

export const LABELS: Record<string, string> = {
  Dealership: 'Dealership',
  Cost: 'Harga',
  Engine: 'Mesin',
  Horsepower: 'Horsepower',
  TopSpeed: 'Top Speed',
  BrakeForce: 'Brake Force',
  Seater: 'Kursi',
  TurboCharger: 'Turbocharger',
  TBoost: 'Turbo Boost',
  SuperCharger: 'Supercharger',
  SBoost: 'Supercharger Boost',
  EngineReability: 'Engine Reliability',
  Color: 'Warna Default',
  Unobtainable: 'Unobtainable',
  Limited: 'Limited',
  FSusStiffness: 'Suspensi Depan',
  RSusStiffness: 'Suspensi Belakang',
  FPreComp: 'Pre-Comp Depan',
  RPreComp: 'Pre-Comp Belakang',
  RimSize: 'Ukuran Velg',
  LipSize: 'Ukuran Lip',
  Lips: 'Deep Dish Lips',
  DefaultTire: 'Offset Ban',
  DefaultRims: 'Offset Velg',
  Rims: 'Aset Velg',
  CarImage: 'Aset Thumbnail',
  CarYear: 'Tahun Internal',
};

export const MAIN_KEYS = [
  'Engine',
  'BrakeForce',
  'Seater',
  'TurboCharger',
  'TBoost',
  'SuperCharger',
  'SBoost',
  'EngineReability',
  'Color',
  'Limited',
] as const;

export const TECH_KEYS = [
  'FSusStiffness',
  'RSusStiffness',
  'FPreComp',
  'RPreComp',
  'RimSize',
  'LipSize',
  'Lips',
  'DefaultTire',
  'DefaultRims',
  'Rims',
  'CarImage',
  'CarYear',
] as const;

export const RESERVED_PROPS = new Set([
  'CarName',
  'Dealership',
  'Cost',
  'Horsepower',
  'TopSpeed',
  'Unobtainable',
]);

export function formatNumber(value: number | null | undefined, prefix = '', suffix = ''): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '-';
  return `${prefix}${nf.format(value)}${suffix}`;
}

export function formatRupiah(value: number | null | undefined): string {
  return formatNumber(value, 'Rp ');
}

export const MAX_VALID_COST = 300_000_000_000;

export function isValidCost(cost: number | null | undefined): cost is number {
  return cost !== null && cost !== undefined && Number.isFinite(cost) && cost < MAX_VALID_COST;
}

export function formatCost(cost: number | null | undefined): string {
  return isValidCost(cost) ? formatRupiah(cost) : 'N/A';
}

export function isValidTopSpeed(speed: number | null | undefined, hp?: number | null): speed is number {
  if (speed === null || speed === undefined || !Number.isFinite(speed) || speed <= 0) return false;
  if (speed >= 1000) return false;
  if (speed > 500 && (hp === null || (hp !== undefined && hp < 300))) return false;
  return true;
}

export function formatTopSpeed(speed: number | null | undefined, hp?: number | null): string {
  return isValidTopSpeed(speed, hp) ? formatNumber(speed, '', ' km/h') : 'N/A';
}

export function toNumeric(value: unknown): number | null {
  if (value === null || value === undefined || value === '' || typeof value === 'boolean') {
    return null;
  }
  const num = Number(value);
  if (!Number.isFinite(num)) return null;
  return Number.isInteger(num) ? num : Math.round(num * 100) / 100;
}

export function parsePositiveInput(raw: string): number | null {
  const trimmed = raw.trim();
  if (!trimmed) return null;
  const num = Number(trimmed);
  return Number.isFinite(num) && num >= 0 ? num : null;
}

export function isNewCar(addedUnixSec: number): boolean {
  return addedUnixSec > 0 && Date.now() - addedUnixSec * 1000 < NEW_TTL_MS;
}

export function isUpdatedCar(updatedUnixSec: number): boolean {
  return updatedUnixSec > 0 && Date.now() - updatedUnixSec * 1000 < UPDATED_TTL_MS;
}

export function formatAgo(timestampMs: number): string {
  if (!Number.isFinite(timestampMs) || timestampMs <= 0) return '';
  const seconds = Math.max(0, Math.floor((Date.now() - timestampMs) / 1000));
  if (seconds < 60) return `${seconds} detik lalu`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)} menit lalu`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)} jam lalu`;
  return `${Math.floor(seconds / 86400)} hari lalu`;
}

export function formatWibDateTime(timestampMs: number, includeSeconds = true): string {
  if (!Number.isFinite(timestampMs) || timestampMs <= 0) return '-';
  const opts: Intl.DateTimeFormatOptions = {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'Asia/Jakarta',
  };
  if (includeSeconds) opts.second = '2-digit';
  return `${new Intl.DateTimeFormat('id-ID', opts).format(new Date(timestampMs)).replace(/\./g, ':')} WIB`;
}

export function getBucketId(slug: string): string {
  let h = 2166136261;
  for (let i = 0; i < slug.length; i++) {
    h = Math.imul(h ^ slug.charCodeAt(i), 16777619) >>> 0;
  }
  return (h & 63).toString(16).padStart(2, '0');
}

export function extractAssetId(value: unknown): string | null {
  if (!value) return null;
  const match = RE_ASSET_ID.exec(String(value));
  return match ? match[1] : null;
}

export interface ParsedColor {
  hex: string;
  label: string;
}

export function parseRobloxColor(value: unknown): ParsedColor | null {
  if (!value || typeof value !== 'object') return null;
  const obj = value as Record<string, unknown>;
  if (!('r' in obj && 'g' in obj && 'b' in obj)) return null;
  const clamp = (n: unknown) => Math.round(Math.min(1, Math.max(0, Number(n) || 0)) * 255);
  const r = clamp(obj.r);
  const g = clamp(obj.g);
  const b = clamp(obj.b);
  const toHex = (n: number) => n.toString(16).padStart(2, '0').toUpperCase();
  const hex = `#${toHex(r)}${toHex(g)}${toHex(b)}`;
  return { hex, label: `${hex} (${r},${g},${b})` };
}

export function formatSpecValue(key: string, value: unknown): string {
  if (key === 'Unobtainable' || key === 'Limited') return 'Ya';
  if (value === '' || value === null || value === undefined) return '-';

  if (typeof value === 'object' && !Array.isArray(value)) {
    const color = parseRobloxColor(value);
    if (color) return color.label;
    const obj = value as Record<string, unknown>;
    if ('x' in obj && 'y' in obj && 'z' in obj) {
      return [obj.x, obj.y, obj.z].map((axis) => formatNumber(toNumeric(axis))).join(' x ');
    }
    return Object.entries(obj)
      .map(([k, v]) => `${k}: ${typeof v === 'number' ? formatNumber(toNumeric(v)) : String(v)}`)
      .join(', ');
  }

  if (Array.isArray(value)) {
    return value
      .map((item) => (typeof item === 'number' ? formatNumber(toNumeric(item)) : String(item)))
      .join(', ');
  }

  if (key === 'Cost') return formatCost(toNumeric(value));
  if (key === 'Horsepower') return formatNumber(toNumeric(value), '', ' HP');
  if (key === 'TopSpeed') {
    const n = toNumeric(value);
    return n !== null && n > 0 && n < 1000 ? formatNumber(n, '', ' km/h') : 'N/A';
  }

  if (key === 'TurboCharger') {
    const n = Math.trunc(toNumeric(value) ?? 0);
    if (n === 0) return 'Tidak ada';
    if (n === 1) return 'Single Turbo';
    if (n === 2) return 'Twin Turbo';
    return `${n}x Turbo`;
  }

  if (key === 'SuperCharger') {
    const n = Math.trunc(toNumeric(value) ?? 0);
    return n === 0 ? 'Tidak ada' : `Ya (${n}x)`;
  }

  if (key === 'TBoost' || key === 'SBoost') {
    return `${formatNumber(toNumeric(value))} PSI`;
  }

  if (key === 'Rims' || key === 'CarImage') {
    const id = extractAssetId(value);
    return id ? `#${id}` : String(value).trim() || '-';
  }

  if (typeof value === 'boolean') return value ? 'Ya' : 'Tidak';
  if (typeof value === 'number') return formatNumber(toNumeric(value));
  return String(value).replace(/\s+/g, ' ').trim() || '-';
}

export async function copyText(text: string): Promise<boolean> {
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
    }
  }
  const textarea = document.createElement('textarea');
  textarea.value = text;
  textarea.setAttribute('readonly', '');
  textarea.className = 'sr-copy';
  document.body.appendChild(textarea);
  textarea.select();
  try {
    return document.execCommand('copy');
  } catch {
    return false;
  } finally {
    textarea.remove();
  }
}
