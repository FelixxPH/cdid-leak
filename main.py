import concurrent.futures
import hashlib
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
STATE_FILE = BASE_DIR / "car_history.json"
BOX_STATE_FILE = BASE_DIR / "box_history.json"
GAME_STATE_FILE = BASE_DIR / "game_history.json"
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

NEW_DAYS = 7
NEW_TTL_SEC = NEW_DAYS * 86400
UPDATED_DAYS = 7
UPDATED_TTL_SEC = UPDATED_DAYS * 86400
REMOVED_DAYS = 14
REMOVED_TTL_SEC = REMOVED_DAYS * 86400
WIB = timezone(timedelta(hours=7))

CF_HEADERS = """/*
  X-Frame-Options: DENY
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: geolocation=(), camera=(), microphone=()

/
  Cache-Control: public, max-age=0, must-revalidate

/index.html
  Cache-Control: public, max-age=0, must-revalidate

/car/*
  Cache-Control: public, max-age=0, must-revalidate

/boxes
  Cache-Control: public, max-age=0, must-revalidate

/boxes/*
  Cache-Control: public, max-age=0, must-revalidate

/compare
  Cache-Control: public, max-age=0, must-revalidate

/compare/*
  Cache-Control: public, max-age=0, must-revalidate

/info
  Cache-Control: public, max-age=0, must-revalidate

/info/*
  Cache-Control: public, max-age=0, must-revalidate

/rims
  Cache-Control: public, max-age=0, must-revalidate

/rims/*
  Cache-Control: public, max-age=0, must-revalidate

/freecam
  Cache-Control: public, max-age=0, must-revalidate

/freecam/*
  Cache-Control: public, max-age=0, must-revalidate

/downloads/release.json
  Cache-Control: public, max-age=0, must-revalidate

/downloads/*
  Cache-Control: public, max-age=3600

/assets/*
  Cache-Control: public, max-age=31536000, immutable

/app/*
  Cache-Control: public, max-age=31536000, immutable

/logo-text.png
  Cache-Control: public, max-age=604800

/data/idx.json
  Cache-Control: public, max-age=0, must-revalidate

/data/game.json
  Cache-Control: public, max-age=0, must-revalidate

/data/b/*
  Cache-Control: public, max-age=0, must-revalidate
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


def simpan_state_atomik(state: dict) -> None:
    sementara = STATE_FILE.with_suffix(".json.tmp")
    sementara.write_text(json.dumps(state, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    sementara.replace(STATE_FILE)


def simpan_box_state_atomik(state: dict) -> None:
    sementara = BOX_STATE_FILE.with_suffix(".json.tmp")
    sementara.write_text(json.dumps(state, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    sementara.replace(BOX_STATE_FILE)


def simpan_game_state_atomik(state: dict) -> None:
    sementara = GAME_STATE_FILE.with_suffix(".json.tmp")
    sementara.write_text(json.dumps(state, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    sementara.replace(GAME_STATE_FILE)


def normalisasi_nilai_diff(v, is_color: bool = False):
    if v is None or isinstance(v, bool):
        return v
    if isinstance(v, int):
        return v
    if isinstance(v, float):
        if v != v or v in (float("inf"), float("-inf")):
            return None
        if is_color:
            return round(round(min(1.0, max(0.0, v)) * 255) / 255, 4)
        r = round(round(v, 4), 2)
        return int(r) if r.is_integer() else r
    if isinstance(v, str):
        return re.sub(r"\s+", " ", v).strip()
    if isinstance(v, dict):
        is_rgb = set(v.keys()) == {"r", "g", "b"}
        return {str(k): normalisasi_nilai_diff(v[k], is_color=is_rgb) for k in sorted(v.keys(), key=str)}
    if isinstance(v, list):
        return [normalisasi_nilai_diff(item) for item in v]
    return str(v)


def nilai_sama_diff(a, b, is_color: bool = False) -> bool:
    if a == b:
        return True
    if (
        not is_color
        and isinstance(a, (int, float))
        and not isinstance(a, bool)
        and isinstance(b, (int, float))
        and not isinstance(b, bool)
    ):
        return abs(float(a) - float(b)) <= 0.015
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        rgb = is_color or set(a.keys()) == {"r", "g", "b"}
        return all(nilai_sama_diff(a[k], b[k], is_color=rgb) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(nilai_sama_diff(x, y, is_color=is_color) for x, y in zip(a, b))
    return False


def hash_props(norm_props: dict) -> str:
    payload = json.dumps(norm_props, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def hitung_perubahan(lama: dict, baru: dict) -> list[dict]:
    semua_key = sorted(set(lama.keys()) | set(baru.keys()))
    perubahan: list[dict] = []
    for k in semua_key:
        old_v = lama.get(k)
        new_v = baru.get(k)
        if not nilai_sama_diff(old_v, new_v, is_color=(k == "Color")):
            perubahan.append({"field": k, "old": old_v, "new": new_v})
    return perubahan


def muat_dan_perbarui_state(data_mobil: dict, sekarang: int) -> tuple[dict[str, dict], int, int, bool]:
    if HISTORY_FILE.is_file():
        raw_fs = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        if not isinstance(raw_fs, dict):
            raise ValueError(f"format {HISTORY_FILE.name} rusak, harus berupa JSON object")
        first_seen = {str(k): int(v or 0) for k, v in raw_fs.items()}
        fs_baru_dibuat = False
    else:
        first_seen = {key: 0 for key in data_mobil}
        simpan_riwayat_atomik(first_seen)
        fs_baru_dibuat = True

    if not STATE_FILE.is_file():
        cars_state: dict[str, dict] = {}
        for key, raw_props in data_mobil.items():
            props = raw_props if isinstance(raw_props, dict) else {}
            norm_snap = normalisasi_nilai_diff(props)
            cars_state[key] = {
                "firstSeen": first_seen.get(key, 0),
                "updatedAt": 0,
                "hash": hash_props(norm_snap),
                "snap": norm_snap,
                "changes": [],
            }
        simpan_state_atomik({"version": 3, "cars": cars_state})
        return cars_state, 0, 0, True

    raw_state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    if not isinstance(raw_state, dict) or not isinstance(raw_state.get("cars"), dict):
        raise ValueError(f"format {STATE_FILE.name} rusak, harus berisi object 'cars'")

    cars_state = raw_state["cars"]
    state_version = int(raw_state.get("version") or 1)
    dimigrasi = False

    if state_version < 3:
        dimigrasi = True
        for key, entri in cars_state.items():
            if not isinstance(entri, dict):
                continue
            raw_snap = data_mobil[key] if key in data_mobil and isinstance(data_mobil[key], dict) else (
                entri.get("snap") if isinstance(entri.get("snap"), dict) else {}
            )
            norm_snap = normalisasi_nilai_diff(raw_snap)
            entri["snap"] = norm_snap
            entri["hash"] = hash_props(norm_snap)

            perubahan_baru: list[dict] = []
            for c in entri.get("changes") or []:
                if not isinstance(c, dict):
                    continue
                field = c.get("field")
                is_col = field == "Color"
                old_norm = normalisasi_nilai_diff(c.get("old"), is_color=is_col)
                new_norm = normalisasi_nilai_diff(c.get("new"), is_color=is_col)
                if not nilai_sama_diff(old_norm, new_norm, is_color=is_col):
                    perubahan_baru.append({"field": field, "old": old_norm, "new": new_norm})

            entri["changes"] = perubahan_baru
            if entri.get("updatedAt", 0) > 0 and not perubahan_baru:
                entri["updatedAt"] = 0

    jumlah_baru = 0
    jumlah_diubah = 0
    fs_diubah = fs_baru_dibuat

    for key, raw_props in data_mobil.items():
        props = raw_props if isinstance(raw_props, dict) else {}
        norm_snap = normalisasi_nilai_diff(props)
        h = hash_props(norm_snap)

        if key not in cars_state:
            ts_baru = first_seen.get(key) if key in first_seen else sekarang
            if key not in first_seen:
                first_seen[key] = sekarang
                fs_diubah = True
                jumlah_baru += 1
            cars_state[key] = {
                "firstSeen": ts_baru,
                "updatedAt": 0,
                "hash": h,
                "snap": norm_snap,
                "changes": [],
            }
        else:
            entri = cars_state[key]
            if int(entri.get("removedAt") or 0) > 0:
                entri["removedAt"] = 0
                dimigrasi = True
            if entri.get("hash") != h:
                lama_snap = entri.get("snap") if isinstance(entri.get("snap"), dict) else {}
                perubahan = hitung_perubahan(lama_snap, norm_snap)
                entri["hash"] = h
                entri["snap"] = norm_snap
                if perubahan:
                    entri["updatedAt"] = sekarang
                    entri["changes"] = perubahan
                    jumlah_diubah += 1
                else:
                    dimigrasi = True

    for key, entri in cars_state.items():
        if key not in data_mobil and isinstance(entri, dict):
            if int(entri.get("removedAt") or 0) == 0:
                entri["removedAt"] = sekarang
                dimigrasi = True

    if fs_diubah:
        simpan_riwayat_atomik(first_seen)
    if dimigrasi or jumlah_baru or jumlah_diubah:
        simpan_state_atomik({"version": 3, "cars": cars_state})

    return cars_state, jumlah_baru, jumlah_diubah, False


def color3_to_hex(color) -> str:
    if isinstance(color, dict):
        r = max(0, min(255, round(float(color.get("r", 0)) * 255)))
        g = max(0, min(255, round(float(color.get("g", 0)) * 255)))
        b = max(0, min(255, round(float(color.get("b", 0)) * 255)))
        return f"#{r:02x}{g:02x}{b:02x}"
    return "#5c9dff"


def normalisasi_box_tiers(tiers: list) -> list[dict]:
    valid_tiers = [t for t in tiers if isinstance(t, dict)]
    valid_tiers.sort(
        key=lambda t: (
            round(max(0.0, min(1.0, float(t.get("Chance") or 0))), 6),
            str(t.get("Name") or "Tier").strip().lower(),
        )
    )
    hasil: list[dict] = []
    for tier in valid_tiers:
        chance = round(max(0.0, min(1.0, float(tier.get("Chance") or 0))), 6)
        raw_items = tier.get("Items") if isinstance(tier.get("Items"), list) else []
        norm_items: list[dict] = []
        for it in raw_items:
            if not isinstance(it, dict):
                continue
            itype = str(it.get("Type") or "").strip()
            iname = str(it.get("Name") or "").strip()
            display = re.sub(r"\s+", " ", str(it.get("DisplayName") or iname or "")).strip()
            img_id = ekstrak_asset_id(it.get("ImageId")) or ""
            norm_items.append({
                "type": itype,
                "name": iname,
                "displayName": display,
                "imgId": img_id,
            })
        norm_items.sort(key=lambda x: (x["type"].lower(), x["name"].lower(), x["displayName"].lower()))
        hasil.append({
            "name": str(tier.get("Name") or "Tier").strip(),
            "color": color3_to_hex(tier.get("Color")),
            "chance": chance,
            "items": norm_items,
        })
    return hasil


def ekstrak_item_hashes(norm_tiers: list[dict]) -> dict[str, str]:
    occ_map: dict[str, list[dict]] = {}
    for idx, tier in enumerate(norm_tiers):
        for item in tier.get("items") or []:
            item_key = f"{item['type'].lower()}:{item['name'].lower()}"
            occ_map.setdefault(item_key, []).append({
                "tierIdx": idx,
                "tier": tier["name"],
                "chance": tier["chance"],
                "displayName": item["displayName"],
                "imgId": item["imgId"],
            })
    return {k: hash_props({"occ": occ_list}) for k, occ_list in occ_map.items()}


def muat_dan_perbarui_box_state(game_data: dict | None, sekarang: int) -> tuple[dict[str, dict], int, int, bool]:
    boxes_raw = (game_data.get("gacha") or {}).get("boxes") or {} if isinstance(game_data, dict) else {}
    if not isinstance(boxes_raw, dict) or not boxes_raw:
        return {}, 0, 0, False

    if not BOX_STATE_FILE.is_file():
        boxes_state: dict[str, dict] = {}
        for box_name, tiers in boxes_raw.items():
            if not isinstance(tiers, list):
                continue
            norm_tiers = normalisasi_box_tiers(tiers)
            h = hash_props({"tiers": norm_tiers})
            item_hashes = ekstrak_item_hashes(norm_tiers)
            boxes_state[box_name] = {
                "firstSeen": 0,
                "updatedAt": 0,
                "hash": h,
                "snap": norm_tiers,
                "items": {
                    ik: {"firstSeen": 0, "updatedAt": 0, "hash": ih}
                    for ik, ih in item_hashes.items()
                },
            }
        simpan_box_state_atomik({"version": 1, "boxes": boxes_state})
        return boxes_state, 0, 0, True

    raw_state = json.loads(BOX_STATE_FILE.read_text(encoding="utf-8"))
    if not isinstance(raw_state, dict) or not isinstance(raw_state.get("boxes"), dict):
        raise ValueError(f"format {BOX_STATE_FILE.name} rusak, harus berisi object 'boxes'")

    boxes_state = raw_state["boxes"]
    jumlah_box_baru = 0
    jumlah_box_diubah = 0

    for box_name, tiers in boxes_raw.items():
        if not isinstance(tiers, list):
            continue
        norm_tiers = normalisasi_box_tiers(tiers)
        h = hash_props({"tiers": norm_tiers})
        item_hashes = ekstrak_item_hashes(norm_tiers)

        if box_name not in boxes_state:
            boxes_state[box_name] = {
                "firstSeen": sekarang,
                "updatedAt": 0,
                "hash": h,
                "snap": norm_tiers,
                "items": {
                    ik: {"firstSeen": 0, "updatedAt": 0, "hash": ih}
                    for ik, ih in item_hashes.items()
                },
            }
            jumlah_box_baru += 1
        else:
            entri = boxes_state[box_name]
            if entri.get("hash") != h:
                lama_items = entri.get("items") if isinstance(entri.get("items"), dict) else {}
                items_baru: dict[str, dict] = {}
                for ik, ih in item_hashes.items():
                    if ik not in lama_items:
                        items_baru[ik] = {"firstSeen": sekarang, "updatedAt": 0, "hash": ih}
                    else:
                        item_lama = lama_items[ik] if isinstance(lama_items[ik], dict) else {}
                        if item_lama.get("hash") != ih:
                            items_baru[ik] = {
                                "firstSeen": int(item_lama.get("firstSeen") or 0),
                                "updatedAt": sekarang,
                                "hash": ih,
                            }
                        else:
                            items_baru[ik] = {
                                "firstSeen": int(item_lama.get("firstSeen") or 0),
                                "updatedAt": int(item_lama.get("updatedAt") or 0),
                                "hash": ih,
                            }
                entri["hash"] = h
                entri["snap"] = norm_tiers
                entri["updatedAt"] = sekarang
                entri["items"] = items_baru
                jumlah_box_diubah += 1

    if jumlah_box_baru or jumlah_box_diubah:
        simpan_box_state_atomik({"version": 1, "boxes": boxes_state})

    return boxes_state, jumlah_box_baru, jumlah_box_diubah, False


def daftar_key_lower(val) -> set[str]:
    out: set[str] = set()
    if isinstance(val, list):
        for item in val:
            if isinstance(item, str) and item.strip():
                out.add(item.strip().lower())
    elif isinstance(val, dict):
        for k, v in val.items():
            if isinstance(v, str) and v.strip():
                out.add(v.strip().lower())
            elif v and isinstance(k, str) and k.strip():
                out.add(k.strip().lower())
    return out


BOX_ORDER = [
    "MinigameBox",
    "RaidBox",
    "LimitedBox",
    "RobuxBox",
    "GamepassBox",
    "LegendaryBox",
    "EpicBox",
    "RareBox",
    "CommonBox",
]

TUNING_MAP = [
    ("ecuRemap", "ecu"),
    ("engineInternals", "internals"),
    ("turboCharger", "turbo"),
    ("superCharger", "supercharger"),
    ("twinCharger", "twincharger"),
]

CATEGORY_MAP = [
    ("limited", "LimitedCar"),
    ("exclusive", "ExclusiveCar"),
    ("luxury", "LuxuryCar"),
    ("rareImport", "RareImportCar"),
    ("retro", "RetroCar"),
    ("emergency", "EmergencyCar"),
    ("newCar", "NewCar"),
]


def kumpulkan_event_asset_items(game_data: dict | None) -> list[dict]:
    if not isinstance(game_data, dict):
        return []
    ea = game_data.get("eventAssets")
    if not isinstance(ea, dict):
        return []
    items: list[dict] = []

    events_map = ea.get("events") or {}
    if isinstance(events_map, dict):
        for folder_name in sorted(events_map.keys()):
            children = events_map.get(folder_name) or []
            cat = "minigameMap" if folder_name == "MinigameMap" else "event"
            if isinstance(children, list):
                for cname in children:
                    if isinstance(cname, str) and cname.strip():
                        items.append({
                            "category": cat,
                            "key": f"{folder_name}/{cname}",
                            "name": cname,
                            "detail": folder_name,
                        })

    for cname in (ea.get("rpTools") or []):
        if isinstance(cname, str) and cname.strip():
            items.append({"category": "rpTool", "key": cname, "name": cname, "detail": "RPTools/Tools"})

    emotes_map = ea.get("emotes") or {}
    if isinstance(emotes_map, dict):
        for ekey in sorted(emotes_map.keys()):
            val = emotes_map.get(ekey)
            if isinstance(val, dict):
                ename = str(val.get("Name") or ekey).strip()
                anim_id = str(val.get("AnimationId") or "").strip()
                items.append({
                    "category": "emote",
                    "key": ekey,
                    "name": ename,
                    "detail": anim_id or ekey,
                })

    for cname in (ea.get("npcVehicles") or []):
        if isinstance(cname, str) and cname.strip():
            items.append({"category": "npcVehicle", "key": cname, "name": cname, "detail": "Asset/NPCVehicle"})

    for cname in (ea.get("planes") or []):
        if isinstance(cname, str) and cname.strip():
            items.append({"category": "plane", "key": cname, "name": cname, "detail": "Asset/Plane"})

    sounds_map = ea.get("sounds") or {}
    if isinstance(sounds_map, dict):
        for sname in sorted(sounds_map.keys()):
            sid = str(sounds_map.get(sname) or "").strip()
            aid = ekstrak_asset_id(sid)
            items.append({
                "category": "sound",
                "key": sname,
                "name": sname,
                "detail": f"rbxassetid://{aid}" if aid else "Belum ada SoundId",
                "assetId": aid,
            })

    return items


def _update_state_section(
    sec_state: dict[str, dict],
    curr_map: dict[str, dict],
    sekarang: int,
    baseline: bool,
) -> tuple[int, int, bool]:
    baru = 0
    diubah = 0
    dirty = False
    for k, raw_snap in curr_map.items():
        norm_snap = normalisasi_nilai_diff(raw_snap)
        h = hash_props(norm_snap)
        if k not in sec_state:
            sec_state[k] = {
                "firstSeen": 0 if baseline else sekarang,
                "updatedAt": 0,
                "hash": h,
                "snap": norm_snap,
                "changes": [],
            }
            if not baseline:
                baru += 1
            dirty = True
        else:
            ent = sec_state[k]
            if ent.get("hash") != h:
                lama_snap = ent.get("snap") if isinstance(ent.get("snap"), dict) else {}
                changes = hitung_perubahan(lama_snap, norm_snap)
                ent["hash"] = h
                ent["snap"] = norm_snap
                if changes and not baseline:
                    ent["updatedAt"] = sekarang
                    ent["changes"] = changes
                    diubah += 1
                dirty = True
    return baru, diubah, dirty


def muat_dan_perbarui_game_state(game_data: dict | None, sekarang: int) -> tuple[dict, bool]:
    if not isinstance(game_data, dict):
        return {}, False

    baseline = not GAME_STATE_FILE.is_file()
    if baseline:
        state: dict = {
            "version": 1,
            "lastPlaceVersion": 0,
            "placeVersionUpdatedAt": 0,
            "sections": {},
        }
    else:
        raw = json.loads(GAME_STATE_FILE.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError(f"format {GAME_STATE_FILE.name} rusak")
        state = raw
        if not isinstance(state.get("sections"), dict):
            state["sections"] = {}

    sections: dict = state["sections"]
    dirty = baseline

    place_ver = ke_angka(game_data.get("placeVersion")) or 0
    if place_ver and int(state.get("lastPlaceVersion") or 0) != int(place_ver):
        state["lastPlaceVersion"] = int(place_ver)
        state["placeVersionUpdatedAt"] = 0 if baseline else sekarang
        dirty = True

    def ensure_sec(name: str) -> dict[str, dict]:
        s = sections.get(name)
        if not isinstance(s, dict):
            s = {}
            sections[name] = s
        return s

    # Rims
    rims_map: dict[str, dict] = {}
    for r in (game_data.get("rims") or []):
        if isinstance(r, dict) and r.get("name"):
            rname = str(r["name"])
            rims_map[rname] = {"texture": str(r.get("texture") or "")}
    _, _, d = _update_state_section(ensure_sec("rims"), rims_map, sekarang, baseline)
    dirty = dirty or d

    # Products
    prod_raw = game_data.get("products") or {}
    for sec_name, src_key in (("gamepass", "gamepass"), ("currency", "currency"), ("prodBox", "box")):
        p_map: dict[str, dict] = {}
        raw_sec = prod_raw.get(src_key) or {}
        if isinstance(raw_sec, dict):
            for k, v in raw_sec.items():
                if isinstance(v, dict):
                    p_map[str(k)] = v
        _, _, d = _update_state_section(ensure_sec(sec_name), p_map, sekarang, baseline)
        dirty = dirty or d

    # Jobs
    jobs_map: dict[str, dict] = {}
    raw_jobs = (game_data.get("jobs") or {}).get("list") or {}
    if isinstance(raw_jobs, dict):
        for k, v in raw_jobs.items():
            if isinstance(v, dict):
                jobs_map[str(k)] = v
    _, _, d = _update_state_section(ensure_sec("jobs"), jobs_map, sekarang, baseline)
    dirty = dirty or d

    # Minigame
    mg_raw = game_data.get("minigame")
    if isinstance(mg_raw, dict):
        _, _, d = _update_state_section(ensure_sec("minigame"), {"minigame": mg_raw}, sekarang, baseline)
        dirty = dirty or d

    # CarPack
    cp_raw = game_data.get("carPack")
    if isinstance(cp_raw, dict):
        _, _, d = _update_state_section(ensure_sec("carPack"), {"carPack": cp_raw}, sekarang, baseline)
        dirty = dirty or d

    # Limited stock
    lim_raw = game_data.get("limitedStock") or {}
    stock_map: dict[str, dict] = {}
    for bucket in ("new", "archive"):
        raw_b = lim_raw.get(bucket) or {}
        if isinstance(raw_b, dict):
            for k, v in raw_b.items():
                stock_map[f"{bucket}:{k}"] = {"stock": ke_angka(v) or 0}
    _, _, d = _update_state_section(ensure_sec("limitedStock"), stock_map, sekarang, baseline)
    dirty = dirty or d

    # Event assets
    ea_map: dict[str, dict] = {}
    for it in kumpulkan_event_asset_items(game_data):
        ea_map[f"{it['category']}:{it['key']}"] = {"name": it["name"], "detail": it["detail"]}
    _, _, d = _update_state_section(ensure_sec("eventAssets"), ea_map, sekarang, baseline)
    dirty = dirty or d

    if dirty:
        simpan_game_state_atomik(state)
    return state, baseline


def _state_markers(entri: dict | None, sekarang: int) -> tuple[int, int, list[dict]]:
    if not isinstance(entri, dict) or sekarang <= 0:
        return 0, 0, []
    fs = int(entri.get("firstSeen") or 0)
    up = int(entri.get("updatedAt") or 0)
    added = fs if (fs > 0 and (sekarang - fs) < NEW_TTL_SEC) else 0
    updated = up if (up > 0 and (sekarang - up) < UPDATED_TTL_SEC) else 0
    changes = entri.get("changes") if (updated > 0 and isinstance(entri.get("changes"), list)) else []
    return added, updated, changes


def kumpulkan_id_aset(data_mobil: dict, game_data: dict | None = None) -> list[str]:
    unik: set[str] = set()
    for props in data_mobil.values():
        if not isinstance(props, dict):
            continue
        for field in ("CarImage", "Rims"):
            aid = ekstrak_asset_id(props.get(field))
            if aid:
                unik.add(aid)

    if isinstance(game_data, dict):
        boxes = (game_data.get("gacha") or {}).get("boxes") or {}
        if isinstance(boxes, dict):
            for tiers in boxes.values():
                if not isinstance(tiers, list):
                    continue
                for tier in tiers:
                    if not isinstance(tier, dict):
                        continue
                    for item in tier.get("Items") or []:
                        if isinstance(item, dict):
                            aid = ekstrak_asset_id(item.get("ImageId"))
                            if aid:
                                unik.add(aid)
        products = game_data.get("products") or {}
        if isinstance(products, dict):
            for section in ("gamepass", "box"):
                sec_data = products.get(section) or {}
                if isinstance(sec_data, dict):
                    for entry in sec_data.values():
                        if isinstance(entry, dict):
                            aid = ekstrak_asset_id(entry.get("Image"))
                            if aid:
                                unik.add(aid)
        rims = game_data.get("rims") or []
        if isinstance(rims, list):
            for rim in rims:
                if isinstance(rim, dict):
                    aid = ekstrak_asset_id(rim.get("texture"))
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


def unduh_semua_aset(
    data_mobil: dict,
    folder_aset: Path,
    lewati_unduh: bool,
    game_data: dict | None = None,
) -> set[str]:
    folder_aset.mkdir(parents=True, exist_ok=True)
    with os.scandir(folder_aset) as isi:
        tersedia = {e.name[:-5] for e in isi if e.name.endswith(".webp") and e.stat().st_size > 0}
    if lewati_unduh:
        return tersedia
    belum = [a for a in kumpulkan_id_aset(data_mobil, game_data) if a not in tersedia]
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
    cars_state: dict[str, dict],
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
        if cost is not None and cost >= 300_000_000_000:
            cost = None
        hp = ke_angka(props.get("Horsepower"))
        speed = ke_angka(props.get("TopSpeed"))
        if speed is not None and (speed <= 0 or speed >= 1000 or (speed > 500 and (hp is None or hp < 300))):
            speed = None
        brake = ke_angka(props.get("BrakeForce"))
        seat_raw = ke_angka(props.get("Seater"))
        seat = int(seat_raw) if seat_raw is not None and seat_raw > 0 else None
        unob = ("Unobtainable" in props) or ("Limited" in props)

        img_id = ekstrak_asset_id(props.get("CarImage"))
        rim_id = ekstrak_asset_id(props.get("Rims"))
        entri = cars_state.get(key) or {}
        ts_pertama = int(entri.get("firstSeen") or 0)
        added = ts_pertama if (ts_pertama > 0 and (sekarang - ts_pertama) < NEW_TTL_SEC) else 0
        ts_ubah = int(entri.get("updatedAt") or 0)
        updated = ts_ubah if (ts_ubah > 0 and (sekarang - ts_ubah) < UPDATED_TTL_SEC) else 0
        changes = entri.get("changes") if (updated > 0 and isinstance(entri.get("changes"), list)) else []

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
            "updated": updated,
            "changes": changes,
            "props": props,
        })

    return daftar


def tulis_indeks(
    daftar_mobil: list[dict],
    mtime: float,
    last_activity_at: int = 0,
    enrichment: dict[str, dict] | None = None,
) -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    dealer_map: dict[str, int] = {}
    asp_map: dict[str, int] = {}
    fuel_map: dict[str, int] = {}
    eng_map: dict[str, int] = {}
    pass_map: dict[str, int] = {}
    bk_map: dict[str, int] = {}
    pl_map: dict[str, int] = {}
    vc_map: dict[str, int] = {}

    def intern(kamus: dict[str, int], teks: str) -> int:
        if teks not in kamus:
            kamus[teks] = len(kamus)
        return kamus[teks]

    enrich = enrichment or {}
    baris = []
    for m in daftar_mobil:
        enr = enrich.get(m["key"].lower()) or {}
        baris.append([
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
            m["updated"],
            [intern(pass_map, p) for p in enr.get("passes", [])],
            [intern(bk_map, b) for b in enr.get("bodykits", [])],
            [intern(pl_map, p) for p in enr.get("plates", [])],
            [intern(vc_map, c) for c in enr.get("classes", [])],
            1 if enr.get("inLimitedList") else 0,
        ])

    indeks = {
        "meta": {
            "updatedMs": int(mtime * 1000),
            "total": len(daftar_mobil),
            "newCount": sum(1 for m in daftar_mobil if m["added"] > 0),
            "updatedCount": sum(1 for m in daftar_mobil if m["updated"] > 0),
            "lastActivityAt": last_activity_at,
        },
        "d": list(dealer_map.keys()),
        "a": list(asp_map.keys()),
        "f": list(fuel_map.keys()),
        "e": list(eng_map.keys()),
        "p": list(pass_map.keys()),
        "bk": list(bk_map.keys()),
        "pl": list(pl_map.keys()),
        "vc": list(vc_map.keys()),
        "r": baris,
    }
    target = DATA_DIR / "idx.json"
    target.write_text(json.dumps(indeks, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return target


def bangun_enrichment_mobil(game_data: dict | None) -> tuple[dict[str, dict], dict[str, list[int]]]:
    if not isinstance(game_data, dict):
        return {}, {}

    enrichment: dict[str, dict] = {}

    def pastikan(kl: str) -> dict:
        ent = enrichment.get(kl)
        if ent is None:
            ent = {}
            enrichment[kl] = ent
        return ent

    tuning = game_data.get("tuning") or {}
    if isinstance(tuning, dict):
        for src_key, code in TUNING_MAP:
            for kl in daftar_key_lower(tuning.get(src_key)):
                pastikan(kl).setdefault("tuning", []).append(code)
        for kl in daftar_key_lower(tuning.get("blacklistMod")):
            pastikan(kl)["noMod"] = True

    cats = game_data.get("categories") or {}
    if isinstance(cats, dict):
        for src_key, label in CATEGORY_MAP:
            for kl in daftar_key_lower(cats.get(src_key)):
                passes_list = pastikan(kl).setdefault("passes", [])
                if label not in passes_list:
                    passes_list.append(label)

    fuel_cars = (game_data.get("fuel") or {}).get("cars") or {}
    if isinstance(fuel_cars, dict):
        for fuel_name in sorted(fuel_cars.keys()):
            for kl in daftar_key_lower(fuel_cars.get(fuel_name)):
                pastikan(kl).setdefault("fuels", []).append(fuel_name)

    boxes = (game_data.get("gacha") or {}).get("boxes") or {}
    if isinstance(boxes, dict):
        ordered_names = [b for b in BOX_ORDER if b in boxes] + sorted(
            b for b in boxes.keys() if b not in BOX_ORDER
        )
        for box_name in ordered_names:
            tiers = boxes.get(box_name)
            if not isinstance(tiers, list):
                continue
            valid_tiers = [t for t in tiers if isinstance(t, dict)]
            valid_tiers.sort(key=lambda t: float(t.get("Chance") or 0))
            prev = 0.0
            for tier in valid_tiers:
                raw_chance = max(0.0, min(1.0, float(tier.get("Chance") or 0)))
                eff_chance = max(0.0, min(1.0, raw_chance - prev))
                prev = max(prev, raw_chance)
                items = tier.get("Items") if isinstance(tier.get("Items"), list) else []
                item_count = max(1, len(items))
                item_chance = eff_chance / item_count
                tier_name = str(tier.get("Name") or "Tier")
                seen_in_tier: set[str] = set()
                for item in items:
                    if not isinstance(item, dict) or item.get("Type") != "Car":
                        continue
                    cname = str(item.get("Name") or "").strip().lower()
                    if not cname or cname in seen_in_tier:
                        continue
                    seen_in_tier.add(cname)
                    pastikan(cname).setdefault("boxes", []).append({
                        "box": box_name,
                        "tier": tier_name,
                        "tierChance": round(raw_chance, 6),
                        "effChance": round(eff_chance, 6),
                        "itemChance": round(item_chance, 8),
                    })

    lim = game_data.get("limitedStock") or {}
    if isinstance(lim, dict):
        for k in (lim.get("archive") or {}):
            if isinstance(k, str) and k.strip():
                pastikan(k.strip().lower())["limitedStock"] = "archive"
        for k in (lim.get("new") or {}):
            if isinstance(k, str) and k.strip():
                pastikan(k.strip().lower())["limitedStock"] = "new"

    rv = game_data.get("refactoredVehicle") or {}
    if isinstance(rv, dict):
        bk_raw = rv.get("bodykits") or {}
        if isinstance(bk_raw, dict):
            for code in ("frontBumper", "rearBumper", "sideSkirt", "roof", "additional"):
                for kl in daftar_key_lower(bk_raw.get(code)):
                    lst = pastikan(kl).setdefault("bodykits", [])
                    if code not in lst:
                        lst.append(code)
        pl_raw = rv.get("plates") or {}
        if isinstance(pl_raw, dict):
            for code in ("red", "dinas", "yellow"):
                for kl in daftar_key_lower(pl_raw.get(code)):
                    lst = pastikan(kl).setdefault("plates", [])
                    if code not in lst:
                        lst.append(code)
        cls_raw = rv.get("classes") or {}
        if isinstance(cls_raw, dict):
            for code in ("bus", "bigVehicle"):
                for kl in daftar_key_lower(cls_raw.get(code)):
                    lst = pastikan(kl).setdefault("classes", [])
                    if code not in lst:
                        lst.append(code)

    for kl in daftar_key_lower(game_data.get("limitedList")):
        pastikan(kl)["inLimitedList"] = True

    odo_map: dict[str, list[int]] = {}
    odo_raw = game_data.get("odometer") or {}
    if isinstance(odo_raw, dict):
        for dealer, val in odo_raw.items():
            if isinstance(val, dict):
                mn = ke_angka(val.get("Min"))
                mx = ke_angka(val.get("Max"))
                if mn is not None and mx is not None:
                    odo_map[str(dealer).strip().lower()] = [int(mn), int(mx)]

    return enrichment, odo_map


def tulis_bucket_detail(
    daftar_mobil: list[dict],
    enrichment: dict[str, dict] | None = None,
    odo_map: dict[str, list[int]] | None = None,
) -> int:
    BUCKETS_DIR.mkdir(parents=True, exist_ok=True)
    buckets: dict[str, dict[str, dict]] = {f"{i:02x}": {} for i in range(BUCKET_COUNT)}
    enr = enrichment or {}
    odo = odo_map or {}

    for m in daftar_mobil:
        bid = bucket_id(m["slug"])
        entry: dict = {
            "rimId": m["rim_id"],
            "props": m["props"],
        }
        if m["updated"] > 0 and m["changes"]:
            entry["updatedAt"] = m["updated"]
            entry["changes"] = m["changes"]

        extra: dict = {}
        raw_extra = enr.get(m["key"].lower())
        if raw_extra:
            extra.update(raw_extra)
        dealer_odo = odo.get(m["dealer"].strip().lower())
        if dealer_odo:
            extra["odometer"] = dealer_odo
        if extra:
            entry["extra"] = extra

        buckets[bid][m["slug"]] = entry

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


def tulis_game_data(
    game_data: dict | None,
    key_to_slug: dict[str, str],
    aset_tersedia: set[str],
    mtime: float,
    boxes_state: dict[str, dict] | None = None,
    sekarang: int = 0,
    game_state: dict | None = None,
    daftar_mobil: list[dict] | None = None,
    cars_state: dict[str, dict] | None = None,
    enrichment: dict[str, dict] | None = None,
) -> Path | None:
    if not isinstance(game_data, dict):
        return None
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    bstate_map = boxes_state or {}
    g_sections = (game_state or {}).get("sections") or {}
    cars_list = daftar_mobil or []
    enrich = enrichment or {}

    gacha_raw = game_data.get("gacha") or {}
    boxes_raw = gacha_raw.get("boxes") or {}
    ordered_names = [b for b in BOX_ORDER if b in boxes_raw] + sorted(
        b for b in boxes_raw.keys() if b not in BOX_ORDER
    )

    boxes_out: list[dict] = []
    for box_name in ordered_names:
        tiers = boxes_raw.get(box_name)
        if not isinstance(tiers, list):
            continue
        bstate = bstate_map.get(box_name) or {}
        b_fs = int(bstate.get("firstSeen") or 0)
        b_up = int(bstate.get("updatedAt") or 0)
        box_added = b_fs if (b_fs > 0 and sekarang > 0 and (sekarang - b_fs) < NEW_TTL_SEC) else 0
        box_updated = b_up if (b_up > 0 and sekarang > 0 and (sekarang - b_up) < UPDATED_TTL_SEC) else 0
        items_state = bstate.get("items") if isinstance(bstate.get("items"), dict) else {}

        valid_tiers = [t for t in tiers if isinstance(t, dict)]
        valid_tiers.sort(
            key=lambda t: (
                float(t.get("Chance") or 0),
                str(t.get("Name") or "Tier").strip().lower(),
            )
        )
        prev = 0.0
        tiers_out: list[dict] = []
        total_items = 0
        for tier in valid_tiers:
            raw_chance = max(0.0, min(1.0, float(tier.get("Chance") or 0)))
            eff_chance = max(0.0, min(1.0, raw_chance - prev))
            prev = max(prev, raw_chance)
            raw_items = tier.get("Items") if isinstance(tier.get("Items"), list) else []
            item_chance = eff_chance / max(1, len(raw_items))
            items_out: list[dict] = []
            for item in raw_items:
                if not isinstance(item, dict):
                    continue
                itype = str(item.get("Type") or "")
                iname = str(item.get("Name") or "")
                display = str(item.get("DisplayName") or iname)
                aid = ekstrak_asset_id(item.get("ImageId"))
                item_obj: dict = {
                    "type": itype,
                    "name": iname,
                    "displayName": display,
                    "imgId": aid if (aid and aid in aset_tersedia) else None,
                    "chance": round(item_chance, 8),
                }
                if itype == "Car":
                    slug = key_to_slug.get(iname.strip().lower())
                    if slug:
                        item_obj["slug"] = slug
                item_key = f"{itype.strip().lower()}:{iname.strip().lower()}"
                ist = items_state.get(item_key)
                if isinstance(ist, dict) and sekarang > 0:
                    i_fs = int(ist.get("firstSeen") or 0)
                    i_up = int(ist.get("updatedAt") or 0)
                    item_added = i_fs if (i_fs > 0 and (sekarang - i_fs) < NEW_TTL_SEC) else 0
                    item_updated = i_up if (i_up > 0 and (sekarang - i_up) < UPDATED_TTL_SEC) else 0
                    if item_added > 0:
                        item_obj["added"] = item_added
                    if item_updated > 0:
                        item_obj["updated"] = item_updated
                items_out.append(item_obj)
            total_items += len(items_out)
            tiers_out.append({
                "name": str(tier.get("Name") or "Tier"),
                "color": color3_to_hex(tier.get("Color")),
                "chance": round(raw_chance, 6),
                "effChance": round(eff_chance, 6),
                "items": items_out,
            })
        boxes_out.append({
            "id": box_name,
            "totalItems": total_items,
            "added": box_added,
            "updated": box_updated,
            "tiers": tiers_out,
        })

    prod_raw = game_data.get("products") or {}
    gp_state = g_sections.get("gamepass") or {}
    cur_state = g_sections.get("currency") or {}
    pbox_state = g_sections.get("prodBox") or {}

    def _attach_markers(obj: dict, ent: dict | None) -> dict:
        added, updated, changes = _state_markers(ent, sekarang)
        if added > 0:
            obj["added"] = added
        if updated > 0:
            obj["updated"] = updated
        if changes:
            obj["changes"] = changes
        return obj

    gamepasses_out: list[dict] = []
    for key, entry in sorted((prod_raw.get("gamepass") or {}).items()):
        if not isinstance(entry, dict):
            continue
        aid = ekstrak_asset_id(entry.get("Image"))
        gamepasses_out.append(_attach_markers({
            "key": key,
            "id": entry.get("Id"),
            "name": str(entry.get("Name") or key),
            "price": ke_angka(entry.get("Price")) or 0,
            "description": str(entry.get("Description") or ""),
            "imgId": aid if (aid and aid in aset_tersedia) else None,
        }, gp_state.get(key)))
    gamepasses_out.sort(key=lambda x: x["price"])

    currency_out: list[dict] = []
    for key, entry in (prod_raw.get("currency") or {}).items():
        if not isinstance(entry, dict):
            continue
        price_rb = ke_angka(entry.get("Price")) or 0
        raw_name = str(entry.get("Name") or key)
        digits = re.sub(r"[^0-9]", "", raw_name)
        amount = int(digits) if digits else 0
        currency_out.append(_attach_markers({
            "key": key,
            "id": entry.get("Id"),
            "name": raw_name,
            "amount": amount,
            "price": price_rb,
            "ratePerRobux": round(amount / price_rb) if price_rb > 0 else 0,
        }, cur_state.get(key)))
    currency_out.sort(key=lambda x: x["price"])

    prod_boxes_out: list[dict] = []
    for key, entry in (prod_raw.get("box") or {}).items():
        if not isinstance(entry, dict):
            continue
        aid = ekstrak_asset_id(entry.get("Image"))
        prod_boxes_out.append(_attach_markers({
            "key": key,
            "id": entry.get("Id"),
            "name": str(entry.get("Name") or key),
            "gachaType": str(entry.get("GachaType") or ""),
            "price": ke_angka(entry.get("Price")) or 0,
            "imgId": aid if (aid and aid in aset_tersedia) else None,
        }, pbox_state.get(key)))

    jobs_raw = game_data.get("jobs") or {}
    job_state = g_sections.get("jobs") or {}
    job_list_out: list[dict] = []
    for key, entry in sorted((jobs_raw.get("list") or {}).items()):
        if not isinstance(entry, dict):
            continue
        job_list_out.append(_attach_markers({
            "key": key,
            "name": str(entry.get("Name") or key),
            "salary": ke_angka(entry.get("Salary")) or 0,
        }, job_state.get(key)))

    mg_out = dict(game_data.get("minigame") or {})
    if mg_out:
        _attach_markers(mg_out, (g_sections.get("minigame") or {}).get("minigame"))

    cp_raw = game_data.get("carPack") or {}
    car_pack_out = None
    if isinstance(cp_raw, dict) and cp_raw.get("Cars"):
        cars_str = str(cp_raw.get("Cars") or "")
        pack_cars = []
        for ckey in [c.strip() for c in cars_str.split(",") if c.strip()]:
            pack_cars.append({
                "key": ckey,
                "slug": key_to_slug.get(ckey.lower()),
            })
        car_pack_out = _attach_markers({
            "productId": cp_raw.get("ProductId"),
            "ends": ke_angka(cp_raw.get("Ends")) or 0,
            "priceBefore": ke_angka(cp_raw.get("PriceBefore")) or 0,
            "ownedShare": ke_angka(cp_raw.get("OwnedShare")) or 0,
            "cars": pack_cars,
        }, (g_sections.get("carPack") or {}).get("carPack"))

    lim_raw = game_data.get("limitedStock") or {}
    stock_state = g_sections.get("limitedStock") or {}
    def norm_stock(d: dict, prefix: str) -> list[dict]:
        rows = []
        for k in sorted(d.keys()):
            rows.append(_attach_markers({
                "key": k,
                "slug": key_to_slug.get(k.lower()),
                "stock": ke_angka(d.get(k)) or 0,
            }, stock_state.get(f"{prefix}:{k}")))
        return rows

    # Rims
    rim_usage: dict[str, int] = {}
    for m in cars_list:
        rid = m.get("rim_id")
        if rid:
            rim_usage[rid] = rim_usage.get(rid, 0) + 1
    rims_state = g_sections.get("rims") or {}
    rims_out: list[dict] = []
    for r in (game_data.get("rims") or []):
        if not isinstance(r, dict) or not r.get("name"):
            continue
        rname = str(r["name"])
        aid = ekstrak_asset_id(r.get("texture"))
        rims_out.append(_attach_markers({
            "name": rname,
            "assetId": aid,
            "imgId": aid if (aid and aid in aset_tersedia) else None,
            "usedByCount": rim_usage.get(aid, 0) if aid else 0,
        }, rims_state.get(rname)))

    def _natural_key(s: str):
        return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", s)]

    rims_out.sort(key=lambda x: _natural_key(x["name"]))

    # Event & hidden assets
    ea_state = g_sections.get("eventAssets") or {}
    ea_out: list[dict] = []
    for it in kumpulkan_event_asset_items(game_data):
        aid = it.get("assetId") or (
            ekstrak_asset_id(it.get("detail")) if it["category"] in ("sound", "emote") else None
        )
        obj = {
            "category": it["category"],
            "key": it["key"],
            "name": it["name"],
            "detail": it["detail"],
        }
        if aid:
            obj["assetId"] = aid
        ea_out.append(_attach_markers(obj, ea_state.get(f"{it['category']}:{it['key']}")))

    # Odometer per dealership
    odo_out: list[dict] = []
    odo_raw = game_data.get("odometer") or {}
    if isinstance(odo_raw, dict):
        for dealer_name in sorted(odo_raw.keys(), key=lambda s: str(s).lower()):
            val = odo_raw.get(dealer_name)
            if isinstance(val, dict):
                mn = ke_angka(val.get("Min"))
                mx = ke_angka(val.get("Max"))
                if mn is not None and mx is not None:
                    odo_out.append({
                        "dealer": str(dealer_name),
                        "min": int(mn),
                        "max": int(mx),
                    })

    # Horns
    horns_raw = (game_data.get("refactoredVehicle") or {}).get("horns") or {}
    horns_out = {
        "hornPack": horns_raw.get("hornPack") if isinstance(horns_raw.get("hornPack"), list) else [],
        "busHorn": horns_raw.get("busHorn") if isinstance(horns_raw.get("busHorn"), list) else [],
    }

    # Leaks summary
    new_cars = [m["slug"] for m in cars_list if m["added"] > 0]
    updated_cars = [
        {"slug": m["slug"], "updated": m["updated"], "changes": m["changes"]}
        for m in cars_list
        if m["updated"] > 0 and m.get("changes")
    ]
    updated_cars.sort(key=lambda x: x["updated"], reverse=True)
    removed_cars: list[dict] = []
    for ckey, ent in (cars_state or {}).items():
        if not isinstance(ent, dict):
            continue
        rem_at = int(ent.get("removedAt") or 0)
        if rem_at > 0 and sekarang > 0 and (sekarang - rem_at) < REMOVED_TTL_SEC:
            snap = ent.get("snap") if isinstance(ent.get("snap"), dict) else {}
            removed_cars.append({
                "key": ckey,
                "name": str(snap.get("CarName") or ckey).strip(),
                "dealer": str(snap.get("Dealership") or "-").strip(),
                "removedAt": rem_at,
            })
    removed_cars.sort(key=lambda x: x["removedAt"], reverse=True)
    hidden_cars = [
        m["slug"]
        for m in cars_list
        if m["unob"] or m["dealer"] == "-" or (enrich.get(m["key"].lower()) or {}).get("inLimitedList")
    ]

    all_products = gamepasses_out + currency_out + prod_boxes_out
    payload = {
        "meta": {
            "updatedMs": int(mtime * 1000),
            "dumpedAt": int(game_data.get("dumpedAt") or mtime),
            "placeId": ke_angka(game_data.get("placeId")) or 0,
            "placeVersion": ke_angka(game_data.get("placeVersion")) or 0,
            "newBoxCount": sum(1 for b in boxes_out if b.get("added", 0) > 0),
            "updatedBoxCount": sum(1 for b in boxes_out if b.get("updated", 0) > 0),
            "newRimCount": sum(1 for r in rims_out if r.get("added", 0) > 0),
            "updatedRimCount": sum(1 for r in rims_out if r.get("updated", 0) > 0),
            "newAssetCount": sum(1 for a in ea_out if a.get("added", 0) > 0),
            "updatedAssetCount": sum(1 for a in ea_out if a.get("updated", 0) > 0),
            "newProductCount": sum(1 for p in all_products if p.get("added", 0) > 0),
            "updatedProductCount": sum(1 for p in all_products if p.get("updated", 0) > 0),
            "newJobCount": sum(1 for j in job_list_out if j.get("added", 0) > 0),
            "updatedJobCount": sum(1 for j in job_list_out if j.get("updated", 0) > 0),
            "removedCarCount": len(removed_cars),
        },
        "gacha": {
            "meta": gacha_raw.get("meta") or {},
            "boxes": boxes_out,
        },
        "vehiclePrices": game_data.get("vehiclePrices") or {},
        "fuelPrices": (game_data.get("fuel") or {}).get("prices") or {},
        "odometer": odo_out,
        "horns": horns_out,
        "jobs": {
            "multiplier": ke_angka(jobs_raw.get("multiplier")) or 1,
            "gamepassBonus": ke_angka(jobs_raw.get("gamepassBonus")) or 0.5,
            "list": job_list_out,
        },
        "minigame": mg_out,
        "products": {
            "gamepass": gamepasses_out,
            "currency": currency_out,
            "box": prod_boxes_out,
        },
        "carPack": car_pack_out,
        "limitedStock": {
            "new": norm_stock(lim_raw.get("new") or {}, "new"),
            "archive": norm_stock(lim_raw.get("archive") or {}, "archive"),
        },
        "rims": rims_out,
        "eventAssets": ea_out,
        "leaks": {
            "newCars": new_cars,
            "updatedCars": updated_cars,
            "removedCars": removed_cars,
            "hiddenCars": hidden_cars,
        },
    }

    target = DATA_DIR / "game.json"
    target.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return target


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
    entri = [
        f"<url><loc>{CANONICAL_BASE}/</loc><lastmod>{day}</lastmod></url>",
        f"<url><loc>{CANONICAL_BASE}/boxes</loc><lastmod>{day}</lastmod></url>",
        f"<url><loc>{CANONICAL_BASE}/rims</loc><lastmod>{day}</lastmod></url>",
        f"<url><loc>{CANONICAL_BASE}/compare</loc><lastmod>{day}</lastmod></url>",
        f"<url><loc>{CANONICAL_BASE}/info</loc><lastmod>{day}</lastmod></url>",
        f"<url><loc>{CANONICAL_BASE}/freecam</loc><lastmod>{day}</lastmod></url>",
    ]
    entri.extend(
        f"<url><loc>{CANONICAL_BASE}/car/{m['slug']}</loc><lastmod>{day}</lastmod></url>"
        for m in daftar_mobil
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(entri)
        + "</urlset>"
    )
    (OUT / "sitemap.xml").write_text(xml, encoding="utf-8")


def salin_downloads() -> None:
    sumber = BASE_DIR / "downloads"
    tujuan = OUT / "downloads"
    tujuan.mkdir(parents=True, exist_ok=True)
    if not sumber.is_dir():
        return
    for item in sumber.iterdir():
        if item.is_file() and item.suffix.lower() in {".json", ".exe", ".apk"}:
            shutil.copy2(item, tujuan / item.name)


def cari_logo() -> Path:
    for kandidat in (BASE_DIR / LOGO_FILE, Path.cwd() / LOGO_FILE):
        if kandidat.is_file():
            return kandidat
    raise FileNotFoundError(f"logo tidak ditemukan: {BASE_DIR / LOGO_FILE}")


def cari_potassium_workspace() -> Path | None:
    kandidat: list[Path] = []
    env_ws = os.environ.get("POTASSIUM_WORKSPACE")
    if env_ws:
        kandidat.append(Path(env_ws))
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        kandidat.append(Path(local_app) / "Potassium" / "workspace")
    kandidat.append(Path.home() / "AppData" / "Local" / "Potassium" / "workspace")
    for p in kandidat:
        if p.is_dir():
            return p
    return None


def resolve_sumber_data(nama: str, lewati_potassium: bool = False) -> Path:
    if not lewati_potassium:
        ws = cari_potassium_workspace()
        if ws:
            sumber = ws / nama
            if sumber.is_file() and sumber.stat().st_size > 0:
                return sumber
    return BASE_DIR / nama


def main() -> None:
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    lewati_unduh = "--no-download" in flags
    lewati_potassium = "--no-sync" in flags or bool(args)

    src = Path(args[0]) if args else resolve_sumber_data("car_data.json", lewati_potassium)
    game_data_src = resolve_sumber_data("game_data.json", lewati_potassium)
    print(f"[src] car_data={src}")
    if game_data_src.is_file():
        print(f"[src] game_data={game_data_src}")

    try:
        logo_src = cari_logo()
        data = json.loads(src.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not data:
            raise ValueError("JSON harus berupa object berisi minimal 1 mobil")

        game_data = None
        if game_data_src.is_file():
            loaded_gd = json.loads(game_data_src.read_text(encoding="utf-8"))
            if isinstance(loaded_gd, dict):
                game_data = loaded_gd

        mtime = max(src.stat().st_mtime, game_data_src.stat().st_mtime if game_data_src.is_file() else 0)
        sekarang = int(time.time())
        cars_state, jumlah_baru, jumlah_diubah, baseline_awal = muat_dan_perbarui_state(data, sekarang)
        boxes_state, jumlah_box_baru, jumlah_box_diubah, box_baseline = muat_dan_perbarui_box_state(game_data, sekarang)
        game_state, game_baseline = muat_dan_perbarui_game_state(game_data, sekarang)

        OUT.mkdir(parents=True, exist_ok=True)
        logo_dst = OUT / LOGO_FILE
        if logo_src.resolve() != logo_dst.resolve():
            shutil.copy2(logo_src, logo_dst)

        aset_tersedia = unduh_semua_aset(data, ASSETS_DIR, lewati_unduh, game_data)
        daftar_mobil = normalisasi_daftar_mobil(data, aset_tersedia, cars_state, sekarang)
        key_to_slug = {m["key"].lower(): m["slug"] for m in daftar_mobil}
        enrichment, odo_map = bangun_enrichment_mobil(game_data)

        bersihkan_file_mpa_lama()
        last_activity_at = max(
            (
                max(int(v.get("firstSeen") or 0), int(v.get("updatedAt") or 0))
                for v in cars_state.values()
                if isinstance(v, dict)
            ),
            default=0,
        )
        path_idx = tulis_indeks(daftar_mobil, mtime, last_activity_at, enrichment)
        bucket_ditulis = tulis_bucket_detail(daftar_mobil, enrichment, odo_map)
        path_game = tulis_game_data(
            game_data,
            key_to_slug,
            aset_tersedia,
            mtime,
            boxes_state,
            sekarang,
            game_state,
            daftar_mobil,
            cars_state,
            enrichment,
        )
        tulis_sitemap(daftar_mobil, mtime)
        salin_downloads()

        (OUT / "_headers").write_text(CF_HEADERS, encoding="utf-8")
        (OUT / "_redirects").write_text(CF_REDIRECTS, encoding="utf-8")
        (OUT / "robots.txt").write_text(ROBOTS_TXT, encoding="utf-8")

        idx_kb = path_idx.stat().st_size / 1024
        game_kb = (path_game.stat().st_size / 1024) if path_game else 0.0
        bucket_kb = sum(p.stat().st_size for p in BUCKETS_DIR.glob("*.json")) / 1024
    except (OSError, ValueError) as err:
        sys.exit(f"gagal kompilasi: {err}")

    info_baru = (
        f"baseline {STATE_FILE.name} dibuat"
        if baseline_awal
        else f"{jumlah_baru} mobil baru, {jumlah_diubah} mobil diperbarui"
    )
    info_box = (
        f", baseline {BOX_STATE_FILE.name} dibuat"
        if box_baseline
        else (f", {jumlah_box_baru} box baru, {jumlah_box_diubah} box diperbarui" if path_game else "")
    )
    game_info = f", game.json={game_kb:.1f}KB" if path_game else ""
    print(
        f"selesai: {len(daftar_mobil)} mobil ({info_baru}{info_box}), {len(aset_tersedia)} gambar, "
        f"idx.json={idx_kb:.1f}KB{game_info}, {BUCKET_COUNT} bucket ({bucket_ditulis} ditulis, total {bucket_kb:.1f}KB)"
    )


if __name__ == "__main__":
    main()
