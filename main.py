import concurrent.futures
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CANONICAL_BASE = "https://cdid-leak.lixlabs.id"
LOGO_FILE = "logo-text.png"
HISTORY_FILE = BASE_DIR / "first_seen.json"
OUT = BASE_DIR / "dist/cdid"
ASSETS_DIR = OUT / "assets"
DATA_DIR = OUT / "data"
BUCKETS_DIR = DATA_DIR / "b"
BUCKET_COUNT = 64

ROBLOX_THUMB_API = "https://thumbnails.roblox.com/v1/assets"
THUMB_SIZE = "420x420"
THUMB_FORMAT = "Webp"
BATCH_SIZE = 100
MAX_WORKERS = 12
HTTP_TIMEOUT = 15
USER_AGENT = "LixLabs-CDID-Compiler/6.0"

RE_ASSET_ID = re.compile(r"(\d{5,})")
RE_TAHUN_NAMA = re.compile(r"\b((?:19|20)\d{2})\b")
RE_TAHUN_KEY = re.compile(r"^((?:19|20)\d{2})")
RE_SLUG = re.compile(r"[^a-z0-9]+")
RE_HYBRID = re.compile(r"hybrid|hev|phev|\+\s*(?:\d+x\s*)?electric|eq\s*boost|48v", re.I)
RE_DIESEL = re.compile(
    r"diesel|tdi|tdci|crdi|vcdi|dtec|2kd|1gd|2gd|1kd|4d56|4n15|4n16|4ja1|4jj|"
    r"4d34|4d31|om6|1vd|yd25|tdv|ld24|ld28|td5|dw-10|j05e|6m61|6m70|dc16|dc131|"
    r"d2066|d11a|d13|dl42|\b2l\b",
    re.I,
)
RE_ROTARY = re.compile(r"rotor|13b", re.I)
RESERVED_WIN = {
    "con", "prn", "aux", "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}

NEW_DAYS = 3
NEW_TTL_SEC = NEW_DAYS * 86400
WIB = timezone(timedelta(hours=7))

CF_HEADERS = """/*
  X-Frame-Options: DENY
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: geolocation=(), camera=(), microphone=()

/assets/*
  Cache-Control: public, max-age=31536000, immutable

/app/*
  Cache-Control: public, max-age=31536000, immutable

/logo-text.png
  Cache-Control: public, max-age=604800

/data/idx.json
  Cache-Control: public, max-age=300

/data/b/*
  Cache-Control: public, max-age=300
"""

CF_REDIRECTS = "/* /index.html 200\n"
ROBOTS_TXT = f"User-agent: *\nAllow: /\nSitemap: {CANONICAL_BASE}/sitemap.xml\n"


def bucket_id(slug: str) -> str:
    h = 2166136261
    for ch in slug.encode("utf-8"):
        h = ((h ^ ch) * 16777619) & 0xFFFFFFFF
    return f"{h & 63:02x}"


def ke_angka(v) -> int | float | None:
    if v is None or v == "" or isinstance(v, bool):
        return None
    try:
        f = float(v)
        if f != f or f in (float("inf"), float("-inf")):
            return None
        return int(f) if f.is_integer() else round(f, 2)
    except (TypeError, ValueError, OverflowError):
        return None


def ekstrak_asset_id(nilai) -> str | None:
    if not nilai:
        return None
    cocok = RE_ASSET_ID.search(str(nilai))
    return cocok.group(1) if cocok else None


def buat_slug_unik(key: str, terpakai: set[str]) -> str:
    dasar = RE_SLUG.sub("-", key.strip().lower()).strip("-") or "mobil"
    if dasar in RESERVED_WIN:
        dasar = f"{dasar}-car"
    kandidat = dasar
    urut = 2
    while kandidat in terpakai:
        kandidat = f"{dasar}-{urut}"
        urut += 1
    terpakai.add(kandidat)
    return kandidat


def deteksi_aspirasi(props: dict, mesin: str) -> str:
    if "electric" in mesin.lower() and not RE_HYBRID.search(mesin):
        return "Electric"
    t = ke_angka(props.get("TurboCharger")) or 0
    s = ke_angka(props.get("SuperCharger")) or 0
    if t > 0 and s > 0:
        return "Twincharged"
    if t >= 2:
        return "Twin Turbo"
    if t == 1:
        return "Turbo"
    if s > 0:
        return "Supercharger"
    return "N/A"


def deteksi_bahan_bakar(mesin: str) -> str:
    if not mesin or mesin == "-":
        return "-"
    if RE_HYBRID.search(mesin):
        return "Hybrid"
    if "electric" in mesin.lower():
        return "Electric"
    if RE_DIESEL.search(mesin):
        return "Diesel"
    if RE_ROTARY.search(mesin):
        return "Rotary"
    return "Bensin"


def simpan_riwayat_atomik(riwayat: dict[str, int]) -> None:
    sementara = HISTORY_FILE.with_suffix(".json.tmp")
    sementara.write_text(json.dumps(riwayat, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    sementara.replace(HISTORY_FILE)


def muat_dan_perbarui_riwayat(data_mobil: dict, sekarang: int) -> tuple[dict[str, int], int, bool]:
    # Run pertama membuat baseline agar mobil lama tidak semuanya tercatat NEW.
    if not HISTORY_FILE.is_file():
        riwayat = {key: 0 for key in data_mobil}
        simpan_riwayat_atomik(riwayat)
        return riwayat, 0, True

    raw = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"format {HISTORY_FILE.name} rusak, harus berupa JSON object")

    riwayat = {str(k): int(v or 0) for k, v in raw.items()}
    tambahan = 0
    for key in data_mobil:
        if key not in riwayat:
            riwayat[key] = sekarang
            tambahan += 1

    if tambahan:
        simpan_riwayat_atomik(riwayat)
    return riwayat, tambahan, False


def kumpulkan_id_aset(data_mobil: dict) -> list[str]:
    unik: set[str] = set()
    for props in data_mobil.values():
        if not isinstance(props, dict):
            continue
        for field in ("CarImage", "Rims"):
            aid = ekstrak_asset_id(props.get(field))
            if aid:
                unik.add(aid)
    return sorted(unik)


def minta_batch_thumbnail(daftar_id: list[str]) -> tuple[dict[str, str], list[str]]:
    params = urllib.parse.urlencode({
        "assetIds": ",".join(daftar_id),
        "returnPolicy": "PlaceHolder",
        "size": THUMB_SIZE,
        "format": THUMB_FORMAT,
        "isCircular": "false",
    })
    req = urllib.request.Request(f"{ROBLOX_THUMB_API}?{params}", headers={"User-Agent": USER_AGENT})

    for percobaan in range(1, 4):
        try:
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            url_map: dict[str, str] = {}
            pending: list[str] = []
            for item in payload.get("data", []):
                tid = str(item.get("targetId", ""))
                state = item.get("state")
                img_url = item.get("imageUrl")
                if state == "Completed" and img_url:
                    url_map[tid] = img_url
                elif state == "Pending" and tid:
                    pending.append(tid)
            return url_map, pending
        except urllib.error.HTTPError as err:
            if err.code in (429, 500, 502, 503, 504) and percobaan < 3:
                jeda = float(err.headers.get("Retry-After") or (2 * percobaan))
                time.sleep(jeda)
                continue
            print(f"[peringatan] batch API gagal HTTP {err.code}", file=sys.stderr)
            return {}, []
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as err:
            if percobaan < 3:
                time.sleep(1.5 * percobaan)
                continue
            print(f"[peringatan] batch API error: {err}", file=sys.stderr)
            return {}, []
    return {}, []


def unduh_satu_aset(asset_id: str, url_gambar: str, folder_aset: Path) -> bool:
    tujuan = folder_aset / f"{asset_id}.webp"
    sementara = folder_aset / f"{asset_id}.webp.tmp"
    req = urllib.request.Request(url_gambar, headers={"User-Agent": USER_AGENT})

    for percobaan in range(1, 3):
        try:
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
                konten = resp.read()
            if not konten:
                return False
            sementara.write_bytes(konten)
            sementara.replace(tujuan)
            return True
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError):
            if sementara.exists():
                sementara.unlink(missing_ok=True)
            if percobaan < 2:
                time.sleep(1.0)
    return False


def unduh_semua_aset(data_mobil: dict, folder_aset: Path, lewati_unduh: bool) -> set[str]:
    folder_aset.mkdir(parents=True, exist_ok=True)
    with os.scandir(folder_aset) as isi:
        tersedia = {e.name[:-5] for e in isi if e.name.endswith(".webp") and e.stat().st_size > 0}
    if lewati_unduh:
        return tersedia
    belum = [a for a in kumpulkan_id_aset(data_mobil) if a not in tersedia]
    if not belum:
        return tersedia

    url_map: dict[str, str] = {}

    def ambil_url(ids: list[str]) -> list[str]:
        tunda: list[str] = []
        batch = [ids[i:i + BATCH_SIZE] for i in range(0, len(ids), BATCH_SIZE)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            for hasil, pending in pool.map(minta_batch_thumbnail, batch):
                url_map.update(hasil)
                tunda.extend(pending)
        return tunda

    print(f"mengambil URL untuk {len(belum)} aset baru...")
    pending = ambil_url(belum)
    if pending:
        time.sleep(1.5)
        ambil_url(pending)

    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        hasil = pool.map(lambda kv: (kv[0], unduh_satu_aset(*kv, folder_aset)), url_map.items())
        for n, (aid, ok) in enumerate(hasil, 1):
            if ok:
                tersedia.add(aid)
            if n % 200 == 0 or n == len(url_map):
                print(f"  progres unduh: {n}/{len(url_map)}")
    return tersedia


def normalisasi_daftar_mobil(
    data_mobil: dict,
    aset_tersedia: set[str],
    riwayat: dict[str, int],
    sekarang: int,
) -> list[dict]:
    terpakai: set[str] = set()
    daftar: list[dict] = []

    for key, raw_props in data_mobil.items():
        props = raw_props if isinstance(raw_props, dict) else {}
        slug = buat_slug_unik(key, terpakai)
        nama = str(props.get("CarName") or key).strip()
        dealer = str(props.get("Dealership") or "-").strip()
        mesin = re.sub(r"\s+", " ", str(props.get("Engine") or "-")).strip()
        asp = deteksi_aspirasi(props, mesin)
        bbm = deteksi_bahan_bakar(mesin)

        cocok_tahun = RE_TAHUN_NAMA.search(nama) or RE_TAHUN_KEY.search(key)
        tahun = int(cocok_tahun.group(1)) if cocok_tahun else None

        cost = ke_angka(props.get("Cost"))
        hp = ke_angka(props.get("Horsepower"))
        speed = ke_angka(props.get("TopSpeed"))
        brake = ke_angka(props.get("BrakeForce"))
        seat_raw = ke_angka(props.get("Seater"))
        seat = int(seat_raw) if seat_raw is not None and seat_raw > 0 else None
        unob = ("Unobtainable" in props) or ("Limited" in props)

        img_id = ekstrak_asset_id(props.get("CarImage"))
        rim_id = ekstrak_asset_id(props.get("Rims"))
        ts_pertama = riwayat.get(key, 0)
        added = ts_pertama if (ts_pertama > 0 and (sekarang - ts_pertama) < NEW_TTL_SEC) else 0

        daftar.append({
            "slug": slug,
            "key": key,
            "name": nama,
            "dealer": dealer,
            "engine": mesin,
            "asp": asp,
            "fuel": bbm,
            "year": tahun,
            "cost": cost,
            "hp": hp,
            "speed": speed,
            "brake": brake,
            "seat": seat,
            "unob": unob,
            "img_id": img_id if img_id in aset_tersedia else None,
            "rim_id": rim_id if rim_id in aset_tersedia else None,
            "added": added,
            "props": props,
        })

    return daftar


def tulis_indeks(daftar_mobil: list[dict], mtime: float) -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    dealer_map: dict[str, int] = {}
    asp_map: dict[str, int] = {}
    fuel_map: dict[str, int] = {}
    eng_map: dict[str, int] = {}

    def intern(kamus: dict[str, int], teks: str) -> int:
        if teks not in kamus:
            kamus[teks] = len(kamus)
        return kamus[teks]

    baris = [
        [
            m["slug"],
            m["key"],
            m["name"],
            intern(dealer_map, m["dealer"]),
            intern(asp_map, m["asp"]),
            intern(fuel_map, m["fuel"]),
            intern(eng_map, m["engine"]),
            m["year"],
            m["cost"],
            m["hp"],
            m["speed"],
            m["brake"],
            m["seat"],
            1 if m["unob"] else 0,
            m["img_id"],
            m["added"],
        ]
        for m in daftar_mobil
    ]

    indeks = {
        "meta": {
            "updatedMs": int(mtime * 1000),
            "total": len(daftar_mobil),
        },
        "d": list(dealer_map.keys()),
        "a": list(asp_map.keys()),
        "f": list(fuel_map.keys()),
        "e": list(eng_map.keys()),
        "r": baris,
    }
    target = DATA_DIR / "idx.json"
    target.write_text(json.dumps(indeks, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return target


def tulis_bucket_detail(daftar_mobil: list[dict]) -> int:
    BUCKETS_DIR.mkdir(parents=True, exist_ok=True)
    buckets: dict[str, dict[str, dict]] = {f"{i:02x}": {} for i in range(BUCKET_COUNT)}
    for m in daftar_mobil:
        bid = bucket_id(m["slug"])
        buckets[bid][m["slug"]] = {
            "rimId": m["rim_id"],
            "props": m["props"],
        }

    ditulis = 0
    for bid, isi in buckets.items():
        target = BUCKETS_DIR / f"{bid}.json"
        teks = json.dumps(isi, ensure_ascii=False, separators=(",", ":"))
        try:
            if target.read_text(encoding="utf-8") == teks:
                continue
        except FileNotFoundError:
            pass
        target.write_text(teks, encoding="utf-8")
        ditulis += 1
    return ditulis


def bersihkan_file_mpa_lama() -> None:
    car_dir = OUT / "car"
    if car_dir.exists():
        shutil.rmtree(car_dir, ignore_errors=True)
    for nama in ("cdid.css", "cdid.js", "car.js", "404.html", "sitemap-cdid.xml"):
        p = OUT / nama
        if p.exists():
            p.unlink(missing_ok=True)


def tulis_sitemap(daftar_mobil: list[dict], mtime: float) -> None:
    day = datetime.fromtimestamp(mtime, tz=WIB).date()
    entri = [f"<url><loc>{CANONICAL_BASE}/</loc><lastmod>{day}</lastmod></url>"]
    entri.extend(
        f"<url><loc>{CANONICAL_BASE}/car/{m['slug']}/</loc><lastmod>{day}</lastmod></url>"
        for m in daftar_mobil
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(entri)
        + "</urlset>"
    )
    (OUT / "sitemap.xml").write_text(xml, encoding="utf-8")


def cari_logo() -> Path:
    for kandidat in (BASE_DIR / LOGO_FILE, Path.cwd() / LOGO_FILE):
        if kandidat.is_file():
            return kandidat
    raise FileNotFoundError(f"logo tidak ditemukan: {BASE_DIR / LOGO_FILE}")


def main() -> None:
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    lewati_unduh = "--no-download" in flags
    src = Path(args[0]) if args else BASE_DIR / "car_data.json"

    try:
        logo_src = cari_logo()
        data = json.loads(src.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not data:
            raise ValueError("JSON harus berupa object berisi minimal 1 mobil")
        mtime = src.stat().st_mtime
        sekarang = int(time.time())
        riwayat, jumlah_baru, baseline_awal = muat_dan_perbarui_riwayat(data, sekarang)

        OUT.mkdir(parents=True, exist_ok=True)
        logo_dst = OUT / LOGO_FILE
        if logo_src.resolve() != logo_dst.resolve():
            shutil.copy2(logo_src, logo_dst)

        aset_tersedia = unduh_semua_aset(data, ASSETS_DIR, lewati_unduh)
        daftar_mobil = normalisasi_daftar_mobil(data, aset_tersedia, riwayat, sekarang)
        bersihkan_file_mpa_lama()
        path_idx = tulis_indeks(daftar_mobil, mtime)
        bucket_ditulis = tulis_bucket_detail(daftar_mobil)
        tulis_sitemap(daftar_mobil, mtime)

        (OUT / "_headers").write_text(CF_HEADERS, encoding="utf-8")
        (OUT / "_redirects").write_text(CF_REDIRECTS, encoding="utf-8")
        (OUT / "robots.txt").write_text(ROBOTS_TXT, encoding="utf-8")

        idx_kb = path_idx.stat().st_size / 1024
        bucket_kb = sum(p.stat().st_size for p in BUCKETS_DIR.glob("*.json")) / 1024
    except (OSError, ValueError) as err:
        sys.exit(f"gagal kompilasi: {err}")

    info_baru = (
        f"baseline {HISTORY_FILE.name} dibuat"
        if baseline_awal
        else f"{jumlah_baru} mobil baru tercatat"
    )
    print(
        f"selesai: {len(daftar_mobil)} mobil ({info_baru}), {len(aset_tersedia)} gambar, "
        f"idx.json={idx_kb:.1f}KB, {BUCKET_COUNT} bucket ({bucket_ditulis} ditulis, total {bucket_kb:.1f}KB)"
    )


if __name__ == "__main__":
    main()
