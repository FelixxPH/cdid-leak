import { formatNumber } from './format';

const DAY_MS = 86400 * 1000;
const FRESH_DAYS = 3;
const WEEK_DAYS = 7;

interface FixedSpecialDate {
  month: number;
  day: number;
  name: string;
}

interface MovableSpecialDate {
  date: string;
  name: string;
}

const FIXED_SPECIAL_DATES: FixedSpecialDate[] = [
  { month: 1, day: 1, name: 'Tahun Baru' },
  { month: 2, day: 14, name: 'Valentine' },
  { month: 8, day: 17, name: '17 Agustus' },
  { month: 10, day: 31, name: 'Halloween' },
  { month: 12, day: 25, name: 'Natal' },
];

const MOVABLE_SPECIAL_DATES: MovableSpecialDate[] = [
  { date: '2025-01-29', name: 'Imlek' },
  { date: '2026-02-17', name: 'Imlek' },
  { date: '2027-02-06', name: 'Imlek' },
  { date: '2028-01-26', name: 'Imlek' },
  { date: '2025-03-01', name: 'Ramadhan' },
  { date: '2026-02-19', name: 'Ramadhan' },
  { date: '2027-02-08', name: 'Ramadhan' },
  { date: '2028-01-28', name: 'Ramadhan' },
  { date: '2025-03-31', name: 'Lebaran' },
  { date: '2026-03-20', name: 'Lebaran' },
  { date: '2027-03-09', name: 'Lebaran' },
  { date: '2028-02-26', name: 'Lebaran' },
  { date: '2025-06-06', name: 'Idul Adha' },
  { date: '2026-05-27', name: 'Idul Adha' },
  { date: '2027-05-16', name: 'Idul Adha' },
  { date: '2028-05-05', name: 'Idul Adha' },
];

const wibDateFmt = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'Asia/Jakarta',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
});

function toDayNumber(year: number, month: number, day: number): number {
  return Math.floor(Date.UTC(year, month - 1, day) / DAY_MS);
}

function getWibTodayParts(nowMs: number): { year: number; dayNum: number } {
  const [y, m, d] = wibDateFmt.format(new Date(nowMs)).split('-').map(Number);
  return { year: y, dayNum: toDayNumber(y, m, d) };
}

export function getNearbySpecialDate(
  refMs = Date.now(),
  lookaheadDays = 3,
  lookbehindDays = 0,
): { name: string; daysUntil: number } | null {
  const { year, dayNum: refDayNum } = getWibTodayParts(refMs);
  const candidates: { name: string; daysUntil: number }[] = [];

  for (const y of [year - 1, year, year + 1]) {
    for (const item of FIXED_SPECIAL_DATES) {
      candidates.push({
        name: item.name,
        daysUntil: toDayNumber(y, item.month, item.day) - refDayNum,
      });
    }
  }

  for (const item of MOVABLE_SPECIAL_DATES) {
    const [y, m, d] = item.date.split('-').map(Number);
    candidates.push({
      name: item.name,
      daysUntil: toDayNumber(y, m, d) - refDayNum,
    });
  }

  let best: { name: string; daysUntil: number } | null = null;

  for (const c of candidates) {
    if (c.daysUntil >= -lookbehindDays && c.daysUntil <= lookaheadDays) {
      if (
        !best ||
        Math.abs(c.daysUntil) < Math.abs(best.daysUntil) ||
        (Math.abs(c.daysUntil) === Math.abs(best.daysUntil) && c.daysUntil > best.daysUntil)
      ) {
        best = c;
      }
    }
  }

  return best;
}

export function getHomeUpdateNotice(params: {
  newCount: number;
  updatedCount: number;
  latestActivitySec: number;
  nowMs?: number;
}): { title: string; desc: string } | null {
  const { newCount, updatedCount, latestActivitySec, nowMs = Date.now() } = params;
  const hasRecent = newCount > 0 || updatedCount > 0;
  const ageDays =
    latestActivitySec > 0 ? Math.max(0, (nowMs - latestActivitySec * 1000) / DAY_MS) : Infinity;

  if (hasRecent) {
    const prefix =
      newCount > 0 && updatedCount > 0
        ? `${formatNumber(newCount)} mobil baru dan ${formatNumber(updatedCount)} mobil diperbarui`
        : newCount > 0
          ? `${formatNumber(newCount)} mobil baru masuk`
          : `${formatNumber(updatedCount)} mobil diperbarui`;

    if (ageDays <= FRESH_DAYS) {
      const upcomingSpecial = getNearbySpecialDate(nowMs, 3, 0);
      const desc = upcomingSpecial
        ? `${prefix} dalam 3 hari terakhir, kemungkinan ada update untuk ${upcomingSpecial.name}.`
        : `${prefix} dalam 3 hari terakhir, kemungkinan akan ada update CDID dalam waktu dekat.`;
      return { title: 'Info update CDID', desc };
    }

    const eventSpecial =
      latestActivitySec > 0 ? getNearbySpecialDate(latestActivitySec * 1000, 3, 3) : null;
    const desc = eventSpecial
      ? `${prefix} minggu ini, kemungkinan terkait update ${eventSpecial.name}.`
      : `${prefix} minggu ini, kemungkinan dari update CDID yang baru rilis.`;
    return { title: 'Info update CDID', desc };
  }

  const upcomingSpecial = getNearbySpecialDate(nowMs, 3, 0);
  if (upcomingSpecial) {
    return {
      title: 'Info update CDID',
      desc: `Kemungkinan ada update untuk ${upcomingSpecial.name} dalam waktu dekat.`,
    };
  }

  if (latestActivitySec > 0 && ageDays > WEEK_DAYS) {
    return {
      title: 'Info update CDID',
      desc: 'Belum ada mobil baru lebih dari seminggu, kemungkinan akan ada update dalam waktu dekat.',
    };
  }

  return null;
}

export function getCarUpdateNote(params: {
  isNew: boolean;
  isUpdated: boolean;
  addedSec: number;
  updatedSec: number;
  nowMs?: number;
}): string | null {
  const { isNew, isUpdated, addedSec, updatedSec, nowMs = Date.now() } = params;
  if (!isNew && !isUpdated) return null;

  const latestCarSec = Math.max(isNew ? addedSec : 0, isUpdated ? updatedSec : 0);
  const ageDays =
    latestCarSec > 0 ? Math.max(0, (nowMs - latestCarSec * 1000) / DAY_MS) : WEEK_DAYS;

  const prefix =
    isNew && isUpdated
      ? 'Baru masuk dan diperbarui'
      : isNew
        ? 'Baru masuk'
        : 'Baru diperbarui';

  if (ageDays <= FRESH_DAYS) {
    const upcomingSpecial = getNearbySpecialDate(nowMs, 3, 0);
    return upcomingSpecial
      ? `${prefix} dalam 3 hari terakhir, kemungkinan ada update untuk ${upcomingSpecial.name}.`
      : `${prefix} dalam 3 hari terakhir, kemungkinan akan ada update CDID dalam waktu dekat.`;
  }

  const eventSpecial =
    latestCarSec > 0 ? getNearbySpecialDate(latestCarSec * 1000, 3, 3) : null;
  return eventSpecial
    ? `${prefix} minggu ini, kemungkinan terkait update ${eventSpecial.name}.`
    : `${prefix} minggu ini, kemungkinan dari update CDID yang baru rilis.`;
}
