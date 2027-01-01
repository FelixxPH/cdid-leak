import { ChevronLeft, ChevronRight, Info, Search, SlidersHorizontal, X } from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { CarCard } from '../components/CarCard';
import { FilterSheet } from '../components/FilterSheet';
import { getCachedCatalog, loadCatalog } from '../lib/catalog';
import {
  BODYKIT_LABELS,
  CLASS_LABELS,
  PLATE_LABELS,
  formatAgo,
  formatNumber,
  formatWibDateTime,
  getPassLabel,
  isNewCar,
  isUpdatedCar,
  parsePositiveInput,
} from '../lib/format';
import { getHomeUpdateNotice } from '../lib/updateInfo';
import {
  DEFAULT_FILTERS,
  type CarSummary,
  type CatalogData,
  type FilterState,
  type SortKey,
  type ViewMode,
} from '../types';

const PER_PAGE = 30;
const INIT_BATCH = 12;
const RAIL_LIMIT = 14;

const VALID_SORTS = new Set<SortKey>([
  'cost:-1',
  'cost:1',
  'year:-1',
  'year:1',
  'added:-1',
  'updated:-1',
  'hp:-1',
  'hp:1',
  'speed:-1',
  'speed:1',
  'brake:-1',
  'seat:-1',
  'name:1',
  'name:-1',
]);

function hasFilterCriteria(f: FilterState): boolean {
  return (
    f.q.trim().length > 0 ||
    f.dealer !== '' ||
    f.fuel !== '' ||
    f.asp !== '' ||
    f.seat !== '' ||
    f.access.length > 0 ||
    f.bodykit !== '' ||
    f.plate !== '' ||
    f.status !== '' ||
    f.yMin !== '' ||
    f.yMax !== '' ||
    f.cMin !== '' ||
    f.cMax !== '' ||
    f.hpMin !== '' ||
    f.spMin !== ''
  );
}

function readStateFromParams(params: URLSearchParams): {
  filters: FilterState;
  mode: ViewMode;
  page: number;
  filterOpen: boolean;
} {
  const statusRaw = params.get('status') ?? '';
  const status: FilterState['status'] =
    statusRaw === '2' || statusRaw === '3' || statusRaw === '4' ? statusRaw : '';
  const sortRaw = params.get('sort') as SortKey | null;
  const sort: SortKey = sortRaw && VALID_SORTS.has(sortRaw) ? sortRaw : DEFAULT_FILTERS.sort;

  const access = Array.from(
    new Set(
      params
        .getAll('access')
        .flatMap((v) => v.split(','))
        .map((v) => v.trim())
        .filter(Boolean),
    ),
  );
  const accessMode: FilterState['accessMode'] =
    params.get('accessMode') === 'all' ? 'all' : 'any';

  const filters: FilterState = {
    q: params.get('q') ?? '',
    dealer: params.get('dealer') ?? '',
    fuel: params.get('fuel') ?? '',
    asp: params.get('asp') ?? '',
    seat: params.get('seat') ?? '',
    access,
    accessMode,
    bodykit: params.get('bodykit') ?? '',
    plate: params.get('plate') ?? '',
    status,
    yMin: params.get('yMin') ?? '',
    yMax: params.get('yMax') ?? '',
    cMin: params.get('cMin') ?? '',
    cMax: params.get('cMax') ?? '',
    hpMin: params.get('hpMin') ?? '',
    spMin: params.get('spMin') ?? '',
    sort,
  };

  const pageRaw = Number.parseInt(params.get('page') ?? '1', 10);
  const page = Number.isFinite(pageRaw) && pageRaw > 0 ? pageRaw : 1;
  const forceAll = hasFilterCriteria(filters) || sort !== DEFAULT_FILTERS.sort;
  const mode: ViewMode = params.get('mode') === 'all' || forceAll ? 'all' : 'browse';
  const filterOpen = params.get('filter') === '1';

  return { filters, mode, page, filterOpen };
}

function buildParamsFromState(
  filters: FilterState,
  mode: ViewMode,
  page: number,
  filterOpen: boolean,
): URLSearchParams {
  const params = new URLSearchParams();
  const q = filters.q.trim();
  if (q) params.set('q', q);
  if (filters.dealer) params.set('dealer', filters.dealer);
  if (filters.fuel) params.set('fuel', filters.fuel);
  if (filters.asp) params.set('asp', filters.asp);
  if (filters.seat) params.set('seat', filters.seat);
  if (filters.access.length > 0) params.set('access', filters.access.join(','));
  if (filters.access.length >= 2 && filters.accessMode === 'all') {
    params.set('accessMode', 'all');
  }
  if (filters.bodykit) params.set('bodykit', filters.bodykit);
  if (filters.plate) params.set('plate', filters.plate);
  if (filters.status) params.set('status', filters.status);
  if (filters.yMin) params.set('yMin', filters.yMin);
  if (filters.yMax) params.set('yMax', filters.yMax);
  if (filters.cMin) params.set('cMin', filters.cMin);
  if (filters.cMax) params.set('cMax', filters.cMax);
  if (filters.hpMin) params.set('hpMin', filters.hpMin);
  if (filters.spMin) params.set('spMin', filters.spMin);
  if (filters.sort !== DEFAULT_FILTERS.sort) params.set('sort', filters.sort);

  if (mode === 'all') {
    if (!hasFilterCriteria(filters) && filters.sort === DEFAULT_FILTERS.sort) {
      params.set('mode', 'all');
    }
    if (page > 1) params.set('page', String(page));
  }
  if (filterOpen) params.set('filter', '1');
  return params;
}

interface RailSection {
  id: string;
  title: string;
  total: number;
  items: CarSummary[];
  onSeeAll: () => void;
}

function RailRow({ section }: { section: RailSection }) {
  const trackRef = useRef<HTMLDivElement>(null);

  const scrollTrack = (dir: -1 | 1) => {
    const el = trackRef.current;
    if (!el) return;
    el.scrollBy({ left: dir * Math.max(240, el.clientWidth * 0.75), behavior: 'smooth' });
  };

  return (
    <section className="rail-sec">
      <div className="rail-head">
        <div className="rail-title-wrap">
          <h2 className="rail-title">{section.title}</h2>
          <span className="rail-count">{formatNumber(section.total)}</span>
        </div>
        <div className="rail-ctrl">
          <button className="rail-all" type="button" onClick={section.onSeeAll}>
            Lihat semua
          </button>
          <button
            className="btn btn-quiet btn-sq"
            type="button"
            aria-label={`Geser kiri ${section.title}`}
            onClick={() => scrollTrack(-1)}
          >
            <ChevronLeft className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
          </button>
          <button
            className="btn btn-quiet btn-sq"
            type="button"
            aria-label={`Geser kanan ${section.title}`}
            onClick={() => scrollTrack(1)}
          >
            <ChevronRight className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
          </button>
        </div>
      </div>
      <div className="rail" ref={trackRef}>
        {section.items.map((car, idx) => (
          <CarCard key={car.slug} car={car} index={idx} />
        ))}
      </div>
    </section>
  );
}

function countAdvancedFilters(f: FilterState): number {
  let n = 0;
  if (f.dealer) n++;
  if (f.fuel) n++;
  if (f.asp) n++;
  if (f.seat) n++;
  n += f.access.length;
  if (f.status) n++;
  if (parsePositiveInput(f.yMin) !== null) n++;
  if (parsePositiveInput(f.yMax) !== null) n++;
  if (parsePositiveInput(f.cMin) !== null) n++;
  if (parsePositiveInput(f.cMax) !== null) n++;
  if (parsePositiveInput(f.hpMin) !== null) n++;
  if (parsePositiveInput(f.spMin) !== null) n++;
  return n;
}

function sortCars(list: CarSummary[], sortKey: SortKey): CarSummary[] {
  const [field, dirStr] = sortKey.split(':') as [string, string];
  const dir = Number(dirStr);

  return list.slice().sort((a, b) => {
    if (field === 'name') return a.name.localeCompare(b.name) * dir;
    if (field === 'added') {
      const df = (a.added - b.added) * dir;
      if (df) return df;
      const yf = Number(a.year === null) - Number(b.year === null) || ((a.year ?? 0) - (b.year ?? 0)) * dir;
      return yf || a.name.localeCompare(b.name);
    }
    if (field === 'updated') {
      const df = (a.updated - b.updated) * dir;
      if (df) return df;
      return (b.cost ?? 0) - (a.cost ?? 0) || a.name.localeCompare(b.name);
    }
    const va = a[field as 'cost' | 'year' | 'hp' | 'speed' | 'brake' | 'seat'];
    const vb = b[field as 'cost' | 'year' | 'hp' | 'speed' | 'brake' | 'seat'];
    if (va === null && vb === null) return a.name.localeCompare(b.name);
    if (va === null) return 1;
    if (vb === null) return -1;
    return (va - vb) * dir || (b.cost ?? 0) - (a.cost ?? 0) || a.name.localeCompare(b.name);
  });
}

export function HomePage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialState = useMemo(() => readStateFromParams(searchParams), []);
  const [catalog, setCatalog] = useState<CatalogData | null>(() => getCachedCatalog());
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<ViewMode>(initialState.mode);
  const [filters, setFilters] = useState<FilterState>(initialState.filters);
  const [searchDraft, setSearchDraft] = useState(initialState.filters.q);
  const [filterOpen, setFilterOpen] = useState(initialState.filterOpen);
  const [curPage, setCurPage] = useState(initialState.page);
  const [mountedCount, setMountedCount] = useState(INIT_BATCH);
  const [agoText, setAgoText] = useState('');

  const searchInputRef = useRef<HTMLInputElement>(null);
  const filterBtnRef = useRef<HTMLButtonElement>(null);
  const sentinelRef = useRef<HTMLDivElement>(null);

  const fetchIndex = useCallback((retry = false) => {
    setError(null);
    loadCatalog(retry)
      .then((data) => setCatalog(data))
      .catch(() => {
        setError('Data tidak dapat diambil. Coba lagi.');
      });
  }, []);

  useEffect(() => {
    document.title = 'CDID Leak | LixLabs';
    if (!catalog) fetchIndex(false);
  }, [catalog, fetchIndex]);

  useEffect(() => {
    if (!catalog) return;
    const legacyKey = searchParams.get('car');
    if (!legacyKey) return;
    const slug = catalog.keyToSlug.get(legacyKey.toLowerCase());
    if (slug) navigate(`/car/${slug}`, { replace: true });
  }, [catalog, searchParams, navigate]);

  useEffect(() => {
    if (searchParams.has('car')) return;
    const next = buildParamsFromState(filters, mode, curPage, filterOpen);
    if (next.toString() !== searchParams.toString()) {
      setSearchParams(next, { replace: true });
    }
  }, [filters, mode, curPage, filterOpen, searchParams, setSearchParams]);

  useEffect(() => {
    if (!catalog) return;
    const update = () => setAgoText(formatAgo(catalog.meta.updatedMs));
    update();
    const timer = window.setInterval(update, 10000);
    return () => window.clearInterval(timer);
  }, [catalog]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setFilters((prev) => {
        if (prev.q === searchDraft) return prev;
        if (searchDraft.trim()) setMode('all');
        setCurPage(1);
        setMountedCount(INIT_BATCH);
        return { ...prev, q: searchDraft };
      });
    }, 160);
    return () => window.clearTimeout(timer);
  }, [searchDraft]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const isEditable =
        target?.tagName === 'INPUT' ||
        target?.tagName === 'TEXTAREA' ||
        target?.tagName === 'SELECT';
      if ((e.key === '/' || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k')) && !isEditable) {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const advCount = useMemo(() => countAdvancedFilters(filters), [filters]);
  const hasAnyFilter = advCount > 0 || filters.q.trim().length > 0;

  const updateFilters = useCallback((patch: Partial<FilterState>) => {
    setFilters((prev) => ({ ...prev, ...patch }));
    setMode('all');
    setCurPage(1);
    setMountedCount(INIT_BATCH);
  }, []);

  const resetToBrowse = useCallback(() => {
    setSearchDraft('');
    setFilters(DEFAULT_FILTERS);
    setMode('browse');
    setCurPage(1);
    setMountedCount(INIT_BATCH);
  }, []);

  const openPreset = useCallback((patch: Partial<FilterState>) => {
    setSearchDraft('');
    setFilters({ ...DEFAULT_FILTERS, ...patch });
    setMode('all');
    setCurPage(1);
    setMountedCount(INIT_BATCH);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, []);

  const { recentNewCount, recentUpdatedCount, latestActivitySec } = useMemo(() => {
    if (!catalog) return { recentNewCount: 0, recentUpdatedCount: 0, latestActivitySec: 0 };
    let newCount = 0;
    let updatedCount = 0;
    let latest = catalog.meta.lastActivityAt ?? 0;
    for (const car of catalog.cars) {
      if (isNewCar(car.added)) {
        newCount++;
        if (car.added > latest) latest = car.added;
      }
      if (isUpdatedCar(car.updated)) {
        updatedCount++;
        if (car.updated > latest) latest = car.updated;
      }
    }
    return { recentNewCount: newCount, recentUpdatedCount: updatedCount, latestActivitySec: latest };
  }, [catalog]);

  const updateNotice = useMemo(
    () =>
      catalog
        ? getHomeUpdateNotice({
            newCount: recentNewCount,
            updatedCount: recentUpdatedCount,
            latestActivitySec,
          })
        : null,
    [catalog, recentNewCount, recentUpdatedCount, latestActivitySec],
  );

  const filteredCars = useMemo(() => {
    if (!catalog) return [];
    const q = filters.q.trim().toLowerCase();
    const yMin = parsePositiveInput(filters.yMin);
    const yMax = parsePositiveInput(filters.yMax);
    const cMin = parsePositiveInput(filters.cMin);
    const cMax = parsePositiveInput(filters.cMax);
    const hpMin = parsePositiveInput(filters.hpMin);
    const spMin = parsePositiveInput(filters.spMin);

    const matched = catalog.cars.filter((car) => {
      if (q && !car.find.includes(q)) return false;
      if (filters.dealer && car.dealer !== filters.dealer) return false;
      if (filters.fuel && car.fuel !== filters.fuel) return false;
      if (filters.asp && car.asp !== filters.asp) return false;
      if (filters.seat) {
        if (car.seat === null) return false;
        if (filters.seat === '8+') {
          if (car.seat < 8) return false;
        } else if (car.seat !== Number(filters.seat)) {
          return false;
        }
      }
      if (filters.access.length > 0) {
        const matchAccess = (token: string) =>
          token === 'none' ? car.passes.length === 0 : car.passes.includes(token);
        if (filters.accessMode === 'all') {
          if (!filters.access.every(matchAccess)) return false;
        } else {
          if (!filters.access.some(matchAccess)) return false;
        }
      }
      if (filters.bodykit) {
        if (filters.bodykit === 'any') {
          if (car.bodykits.length === 0) return false;
        } else if (!car.bodykits.includes(filters.bodykit)) {
          return false;
        }
      }
      if (filters.plate) {
        const isPlate = car.plates.includes(filters.plate);
        const isClass = car.classes.includes(filters.plate);
        if (!isPlate && !isClass) return false;
      }
      if (filters.status) {
        if (filters.status === '2') {
          if (!isNewCar(car.added)) return false;
        } else if (filters.status === '3') {
          if (!isUpdatedCar(car.updated)) return false;
        } else if (filters.status === '4') {
          if (!car.unob && car.dealer !== '-' && !car.inLimitedList) return false;
        }
      }
      if (yMin !== null && (car.year === null || car.year < yMin)) return false;
      if (yMax !== null && (car.year === null || car.year > yMax)) return false;
      if (cMin !== null && (car.cost === null || car.cost < cMin * 1e6)) return false;
      if (cMax !== null && (car.cost === null || car.cost > cMax * 1e6)) return false;
      if (hpMin !== null && (car.hp === null || car.hp < hpMin)) return false;
      if (spMin !== null && (car.speed === null || car.speed < spMin)) return false;
      return true;
    });

    return sortCars(matched, filters.sort);
  }, [catalog, filters]);

  const totalPages = Math.max(1, Math.ceil(filteredCars.length / PER_PAGE));
  const safePage = Math.min(curPage, totalPages);
  const pageSlice = useMemo(() => {
    const start = (safePage - 1) * PER_PAGE;
    return filteredCars.slice(start, start + PER_PAGE);
  }, [filteredCars, safePage]);
  const visibleSlice = useMemo(
    () => pageSlice.slice(0, mountedCount),
    [pageSlice, mountedCount],
  );

  useEffect(() => {
    if (mode !== 'all' || mountedCount >= pageSlice.length) return;
    const target = sentinelRef.current;
    if (!target || typeof IntersectionObserver === 'undefined') {
      setMountedCount(pageSlice.length);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          setMountedCount((prev) => Math.min(pageSlice.length, prev + INIT_BATCH));
        }
      },
      { rootMargin: '220px 0px' },
    );
    observer.observe(target);
    return () => observer.disconnect();
  }, [mode, mountedCount, pageSlice.length]);

  const railSections = useMemo<RailSection[]>(() => {
    if (!catalog) return [];
    const byCost = sortCars(catalog.cars, 'cost:-1');
    const byYear = sortCars(catalog.cars, 'year:-1');
    const bySpeed = sortCars(catalog.cars, 'speed:-1');
    const newCars = byCost
      .filter((c) => isNewCar(c.added))
      .sort((a, b) => b.added - a.added || (b.cost ?? 0) - (a.cost ?? 0));
    const updatedCars = byCost
      .filter((c) => isUpdatedCar(c.updated))
      .sort((a, b) => b.updated - a.updated || (b.cost ?? 0) - (a.cost ?? 0));
    const exclusiveCars = byCost.filter((c) => c.passes.includes('ExclusiveCar'));
    const limitedCars = byCost.filter((c) => c.passes.includes('LimitedCar'));

    const sections: RailSection[] = [];
    if (newCars.length > 0) {
      sections.push({
        id: 'baru',
        title: 'Baru Masuk Web',
        total: newCars.length,
        items: newCars.slice(0, RAIL_LIMIT),
        onSeeAll: () => openPreset({ status: '2', sort: 'added:-1' }),
      });
    }
    if (updatedCars.length > 0) {
      sections.push({
        id: 'diperbarui',
        title: 'Baru Diperbarui',
        total: updatedCars.length,
        items: updatedCars.slice(0, RAIL_LIMIT),
        onSeeAll: () => openPreset({ status: '3', sort: 'updated:-1' }),
      });
    }
    sections.push(
      {
        id: 'tahun',
        title: 'Tahun Terbaru',
        total: catalog.cars.length,
        items: byYear.slice(0, RAIL_LIMIT),
        onSeeAll: () => openPreset({ sort: 'year:-1' }),
      },
      {
        id: 'termahal',
        title: 'Termahal',
        total: catalog.cars.length,
        items: byCost.slice(0, RAIL_LIMIT),
        onSeeAll: () => openPreset({ sort: 'cost:-1' }),
      },
      {
        id: 'speed',
        title: 'Top Speed Tertinggi',
        total: catalog.cars.length,
        items: bySpeed.slice(0, RAIL_LIMIT),
        onSeeAll: () => openPreset({ sort: 'speed:-1' }),
      },
    );
    if (exclusiveCars.length > 0) {
      sections.push({
        id: 'exclusive',
        title: 'Exclusive',
        total: exclusiveCars.length,
        items: exclusiveCars.slice(0, RAIL_LIMIT),
        onSeeAll: () => openPreset({ access: ['ExclusiveCar'], sort: 'cost:-1' }),
      });
    }
    if (limitedCars.length > 0) {
      sections.push({
        id: 'limited',
        title: 'Limited',
        total: limitedCars.length,
        items: limitedCars.slice(0, RAIL_LIMIT),
        onSeeAll: () => openPreset({ access: ['LimitedCar'], sort: 'cost:-1' }),
      });
    }

    Array.from(catalog.dealerGroups.entries())
      .sort((a, b) => b[1].length - a[1].length)
      .slice(0, 5)
      .forEach(([dealer, list]) => {
        sections.push({
          id: `dealer-${dealer}`,
          title: dealer,
          total: list.length,
          items: list.slice(0, RAIL_LIMIT),
          onSeeAll: () => openPreset({ dealer, sort: 'cost:-1' }),
        });
      });

    return sections;
  }, [catalog, openPreset]);

  const activeChips = useMemo(() => {
    const chips: { key: string; label: string; clear: () => void }[] = [];
    if (filters.q.trim()) {
      chips.push({
        key: 'q',
        label: `Cari: ${filters.q.trim()}`,
        clear: () => {
          setSearchDraft('');
          setFilters((prev) => ({ ...prev, q: '' }));
        },
      });
    }
    if (filters.dealer) {
      chips.push({
        key: 'dealer',
        label: filters.dealer,
        clear: () => updateFilters({ dealer: '' }),
      });
    }
    if (filters.fuel) {
      chips.push({
        key: 'fuel',
        label: filters.fuel,
        clear: () => updateFilters({ fuel: '' }),
      });
    }
    if (filters.asp) {
      chips.push({
        key: 'asp',
        label: filters.asp,
        clear: () => updateFilters({ asp: '' }),
      });
    }
    if (filters.seat) {
      chips.push({
        key: 'seat',
        label: `${filters.seat} kursi`,
        clear: () => updateFilters({ seat: '' }),
      });
    }
    for (const token of filters.access) {
      chips.push({
        key: `access:${token}`,
        label: token === 'none' ? 'Standar (tanpa badge)' : getPassLabel(token),
        clear: () =>
          updateFilters({
            access: filters.access.filter((item) => item !== token),
          }),
      });
    }
    if (filters.access.length >= 2 && filters.accessMode === 'all') {
      chips.push({
        key: 'accessMode',
        label: 'Akses: Harus semua',
        clear: () => updateFilters({ accessMode: 'any' }),
      });
    }
    if (filters.bodykit) {
      chips.push({
        key: 'bodykit',
        label: filters.bodykit === 'any' ? 'Ada Bodykit' : `Bodykit: ${BODYKIT_LABELS[filters.bodykit] ?? filters.bodykit}`,
        clear: () => updateFilters({ bodykit: '' }),
      });
    }
    if (filters.plate) {
      chips.push({
        key: 'plate',
        label: PLATE_LABELS[filters.plate] ?? CLASS_LABELS[filters.plate] ?? filters.plate,
        clear: () => updateFilters({ plate: '' }),
      });
    }
    if (filters.status) {
      const label =
        filters.status === '2'
          ? 'Baru masuk web'
          : filters.status === '3'
            ? 'Baru diperbarui'
            : 'Unobtainable / Hidden';
      chips.push({
        key: 'status',
        label,
        clear: () => updateFilters({ status: '' }),
      });
    }
    if (filters.yMin) chips.push({ key: 'yMin', label: `Tahun >= ${filters.yMin}`, clear: () => updateFilters({ yMin: '' }) });
    if (filters.yMax) chips.push({ key: 'yMax', label: `Tahun <= ${filters.yMax}`, clear: () => updateFilters({ yMax: '' }) });
    if (filters.cMin) chips.push({ key: 'cMin', label: `>= Rp ${filters.cMin} jt`, clear: () => updateFilters({ cMin: '' }) });
    if (filters.cMax) chips.push({ key: 'cMax', label: `<= Rp ${filters.cMax} jt`, clear: () => updateFilters({ cMax: '' }) });
    if (filters.hpMin) chips.push({ key: 'hpMin', label: `>= ${filters.hpMin} HP`, clear: () => updateFilters({ hpMin: '' }) });
    if (filters.spMin) chips.push({ key: 'spMin', label: `>= ${filters.spMin} km/h`, clear: () => updateFilters({ spMin: '' }) });
    return chips;
  }, [filters, updateFilters]);

  const pageStart = (safePage - 1) * PER_PAGE + 1;

  return (
    <main id="main" className="wrap home-main page-enter">
      <section className="hero">
        <div className="series">Car Driving Indonesia</div>
        <h1 className="hero-title">Fastest CDID Leak.</h1>
        <p className="hero-sub">
          Cek harga, spesifikasi, dan ketersediaan mobil.
        </p>
        <p className="hero-meta">
          {catalog ? (
            <>
              <strong>{formatNumber(catalog.meta.total)}</strong> mobil
              {recentNewCount > 0 ? ` · ${formatNumber(recentNewCount)} baru` : ''}
              {recentUpdatedCount > 0 ? ` · ${formatNumber(recentUpdatedCount)} diperbarui` : ''}
              {' · update '}
              <time dateTime={new Date(catalog.meta.updatedMs).toISOString()}>
                {formatWibDateTime(catalog.meta.updatedMs, true)}
              </time>
              {agoText ? ` (${agoText})` : ''}
            </>
          ) : (
            'Memuat daftar mobil...'
          )}
        </p>
      </section>

      {updateNotice && (
        <section className="update-notice" aria-label="Informasi pembaruan CDID">
          <div className="update-notice-body">
            <Info className="update-notice-ico" strokeWidth={1.75} aria-hidden="true" />
            <div className="update-notice-text">
              <strong className="update-notice-title">{updateNotice.title}</strong>
              <p className="update-notice-desc">{updateNotice.desc}</p>
            </div>
          </div>
          {(recentNewCount > 0 || recentUpdatedCount > 0) && (
            <div className="update-notice-actions">
              {recentNewCount > 0 && (
                <button
                  className="btn btn-quiet btn-sm"
                  type="button"
                  onClick={() => openPreset({ status: '2', sort: 'added:-1' })}
                >
                  Mobil baru ({formatNumber(recentNewCount)})
                </button>
              )}
              {recentUpdatedCount > 0 && (
                <button
                  className="btn btn-quiet btn-sm"
                  type="button"
                  onClick={() => openPreset({ status: '3', sort: 'updated:-1' })}
                >
                  Diperbarui ({formatNumber(recentUpdatedCount)})
                </button>
              )}
            </div>
          )}
        </section>
      )}

      <div className="bar">
        <div className="search-wrap">
          <Search className="search-ico" strokeWidth={1.75} aria-hidden="true" />
          <input
            ref={searchInputRef}
            className="search-input"
            type="search"
            value={searchDraft}
            onChange={(e) => setSearchDraft(e.target.value)}
            placeholder="Cari mobil, mesin, dealer (/)"
            aria-label="Cari mobil"
          />
          {searchDraft && (
            <button
              className="search-clear"
              type="button"
              aria-label="Hapus pencarian"
              onClick={() => {
                setSearchDraft('');
                setFilters((prev) => ({ ...prev, q: '' }));
                searchInputRef.current?.focus();
              }}
            >
              <X className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
            </button>
          )}
        </div>

        <div className="seg" role="group" aria-label="Mode tampilan">
          <button
            className="seg-btn"
            type="button"
            aria-pressed={mode === 'browse'}
            onClick={() => {
              resetToBrowse();
              setMode('browse');
            }}
          >
            Jelajah
          </button>
          <button
            className="seg-btn"
            type="button"
            aria-pressed={mode === 'all'}
            onClick={() => {
              setMode('all');
              setCurPage(1);
              setMountedCount(INIT_BATCH);
            }}
          >
            Semua
          </button>
        </div>

        <select
          className="ctl-select bar-sort"
          value={filters.sort}
          aria-label="Urutkan"
          onChange={(e) => updateFilters({ sort: e.target.value as SortKey })}
        >
          <option value="cost:-1">Harga tertinggi</option>
          <option value="cost:1">Harga terendah</option>
          <option value="year:-1">Tahun terbaru</option>
          <option value="year:1">Tahun terlama</option>
          <option value="added:-1">Baru masuk web</option>
          <option value="updated:-1">Baru diperbarui</option>
          <option value="hp:-1">HP tertinggi</option>
          <option value="hp:1">HP terendah</option>
          <option value="speed:-1">Top speed tertinggi</option>
          <option value="speed:1">Top speed terendah</option>
          <option value="brake:-1">Brake tertinggi</option>
          <option value="seat:-1">Kursi terbanyak</option>
          <option value="name:1">Nama A-Z</option>
          <option value="name:-1">Nama Z-A</option>
        </select>

        <button
          ref={filterBtnRef}
          className="btn btn-quiet"
          type="button"
          aria-expanded={filterOpen}
          aria-controls="adv-filters"
          onClick={() => setFilterOpen((prev) => !prev)}
          disabled={!catalog}
        >
          <SlidersHorizontal className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
          <span>{advCount > 0 ? `Filter (${advCount})` : 'Filter'}</span>
        </button>
      </div>

      {catalog && (
        <FilterSheet
          open={filterOpen}
          onClose={() => setFilterOpen(false)}
          filters={filters}
          catalog={catalog}
          onChange={updateFilters}
          onReset={resetToBrowse}
          triggerRef={filterBtnRef}
        />
      )}

      {activeChips.length > 0 && (
        <div className="chip-row chip-row-bar" aria-label="Filter aktif">
          {activeChips.map((chip) => (
            <button
              key={chip.key}
              className="chip"
              type="button"
              onClick={chip.clear}
              aria-label={`Hapus filter ${chip.label}`}
            >
              <span>{chip.label}</span>
              <X className="ico-sm" strokeWidth={1.75} aria-hidden="true" />
            </button>
          ))}
          <button className="chip-clear-all" type="button" onClick={resetToBrowse}>
            Reset semua
          </button>
        </div>
      )}

      {error && (
        <div className="state-box" role="alert">
          <h2 className="state-title">Gagal memuat mobil</h2>
          <p className="state-desc">{error}</p>
          <button className="btn btn-primary btn-sm" type="button" onClick={() => fetchIndex(true)}>
            Coba lagi
          </button>
        </div>
      )}

      {!catalog && !error && (
        <section aria-busy="true" aria-label="Memuat daftar mobil">
          <p className="sr-only">Memuat daftar mobil...</p>
          <div className="skeleton-grid">
            {Array.from({ length: 8 }).map((_, i) => (
              <div key={i} className="skeleton-card">
                <div className="skeleton-media" />
                <div className="skeleton-body">
                  <div className="skeleton-line" />
                  <div className="skeleton-line short" />
                  <div className="skeleton-line tiny" />
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {catalog && mode === 'browse' && (
        <div className="rails panel-enter" key="browse">
          {railSections.map((section) => (
            <RailRow key={section.id} section={section} />
          ))}
        </div>
      )}

      {catalog && mode === 'all' && (
        <section className="panel-enter" key="all">
          <div className="meta-bar">
            <span aria-live="polite">
              {filteredCars.length === catalog.cars.length
                ? `${formatNumber(catalog.cars.length)} mobil`
                : `${formatNumber(filteredCars.length)} dari ${formatNumber(catalog.cars.length)} mobil`}
            </span>
            <div className="meta-right">
              {filteredCars.length > 0 && (
                <span className="pg-info">
                  Hal. {safePage}/{totalPages}
                </span>
              )}
              {hasAnyFilter && (
                <button className="btn btn-quiet btn-sm" type="button" onClick={resetToBrowse}>
                  Reset
                </button>
              )}
            </div>
          </div>

          {filteredCars.length === 0 ? (
            <div className="state-box">
              <h2 className="state-title">Tidak ada mobil yang cocok</h2>
              <p className="state-desc">Ubah kata kunci atau reset filter.</p>
              <button className="btn btn-quiet btn-sm" type="button" onClick={resetToBrowse}>
                Reset filter
              </button>
            </div>
          ) : (
            <>
              <div className="grid-cards">
                {visibleSlice.map((car, idx) => (
                  <CarCard key={car.slug} car={car} index={idx % INIT_BATCH} />
                ))}
              </div>
              <div ref={sentinelRef} className="sentinel" aria-hidden="true" />
              {totalPages > 1 && (
                <nav className="pager" aria-label="Navigasi halaman">
                  <span className="pg-info">
                    Hal. {safePage} / {totalPages} ({formatNumber(pageStart)}-
                    {formatNumber(pageStart + pageSlice.length - 1)})
                  </span>
                  <div className="pg-actions">
                    <button
                      className="btn btn-quiet btn-sm"
                      type="button"
                      disabled={safePage <= 1}
                      onClick={() => {
                        setCurPage((p) => Math.max(1, p - 1));
                        setMountedCount(INIT_BATCH);
                        window.scrollTo({ top: 0, behavior: 'smooth' });
                      }}
                    >
                      Sebelumnya
                    </button>
                    <button
                      className="btn btn-quiet btn-sm"
                      type="button"
                      disabled={safePage >= totalPages}
                      onClick={() => {
                        setCurPage((p) => Math.min(totalPages, p + 1));
                        setMountedCount(INIT_BATCH);
                        window.scrollTo({ top: 0, behavior: 'smooth' });
                      }}
                    >
                      Berikutnya
                    </button>
                  </div>
                </nav>
              )}
            </>
          )}
        </section>
      )}
    </main>
  );
}
