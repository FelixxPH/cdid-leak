"""UDP wire protocol validation and encoders for CDID Freecam Controller."""

from __future__ import annotations

import json
import math
import secrets
from typing import Any

PROTOCOL_VERSION = 1
APP_ID = "cdid-freecam"
DISCOVERY_PORT = 5005
CONTROL_PORT = 5006
MEDIA_PORT = 5007
MAX_PACKET_BYTES = 1024
HEARTBEAT_TIMEOUT_SEC = 1.0
MAX_GYRO_DELTA = 120.0
MAX_ZOOM_DELTA = 6
MAX_CLIENT_ID_LEN = 64
MAX_ACCESS_CODE_LEN = 32
ACCESS_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_access_code(length: int = 6) -> str:
    """Generate a readable, unambiguous uppercase pairing code."""
    return "".join(secrets.choice(ACCESS_CODE_ALPHABET) for _ in range(max(4, int(length))))

ALLOWED_KEYS = frozenset({"W", "A", "S", "D", "Q", "E", "Z", "C", "R", "X"})
ALLOWED_SPEEDS = frozenset({"slow", "normal", "fast"})
ALLOWED_ACTIONS = frozenset(
    {
        "toggle_freecam",
        "reset_roll_r",
        "reset_roll_x",
        "release_all",
        "speed_step_up",
        "speed_step_down",
        "capture_photo",
        "toggle_video",
        "start_cine",
        "reset_cine",
        "stop_cine",
        "calibrate_pitch",
        "lock_target",
        "unlock_target",
    }
)
ALLOWED_ASPECTS = frozenset({"16:9", "9:16", "4:3", "1:1", "21:9"})


def _is_non_negative_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _parse_gyro_delta(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    num = float(value)
    if not math.isfinite(num):
        return None
    if num > MAX_GYRO_DELTA:
        return MAX_GYRO_DELTA
    if num < -MAX_GYRO_DELTA:
        return -MAX_GYRO_DELTA
    return num


def _extract_code(obj: dict[str, Any]) -> str | None:
    raw = obj.get("code")
    if isinstance(raw, str):
        cleaned = raw.strip().upper()[:MAX_ACCESS_CODE_LEN]
        return cleaned if cleaned else None
    return None


def parse_packet(raw: bytes) -> dict[str, Any] | None:
    """Validate and normalize a single UDP datagram; return None if invalid."""
    if not raw or len(raw) > MAX_PACKET_BYTES:
        return None
    try:
        obj = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(obj, dict):
        return None
    if obj.get("v") != PROTOCOL_VERSION:
        return None

    pkt_type = obj.get("type")
    if not isinstance(pkt_type, str):
        return None

    if pkt_type == "discover":
        if obj.get("app") != APP_ID:
            return None
        return {"v": PROTOCOL_VERSION, "type": "discover", "app": APP_ID}

    if pkt_type == "hello":
        client_id = obj.get("client_id")
        if not isinstance(client_id, str):
            return None
        client_id = client_id.strip()
        if not client_id or len(client_id) > MAX_CLIENT_ID_LEN:
            return None
        out: dict[str, Any] = {
            "v": PROTOCOL_VERSION,
            "type": "hello",
            "client_id": client_id,
        }
        if isinstance(obj.get("auto_freecam"), bool):
            out["auto_freecam"] = obj["auto_freecam"]
        if isinstance(obj.get("look_hold_rmb"), bool):
            out["look_hold_rmb"] = obj["look_hold_rmb"]
        code = _extract_code(obj)
        if code is not None:
            out["code"] = code
        return out

    if pkt_type == "input":
        seq = obj.get("seq")
        ts = obj.get("ts")
        if not _is_non_negative_int(seq) or not _is_non_negative_int(ts):
            return None

        raw_keys = obj.get("keys", [])
        if not isinstance(raw_keys, list) or len(raw_keys) > len(ALLOWED_KEYS) * 2:
            return None
        keys = frozenset(k for k in raw_keys if isinstance(k, str) and k in ALLOWED_KEYS)

        gyro_dx = _parse_gyro_delta(obj.get("gyro_dx", 0.0))
        gyro_dy = _parse_gyro_delta(obj.get("gyro_dy", 0.0))
        if gyro_dx is None or gyro_dy is None:
            return None

        gyro_on = obj.get("gyro_on", False)
        if not isinstance(gyro_on, bool):
            return None

        speed = obj.get("speed", "normal")
        if not isinstance(speed, str) or speed not in ALLOWED_SPEEDS:
            speed = "normal"

        look_hold_rmb = obj.get("look_hold_rmb", True)
        if not isinstance(look_hold_rmb, bool):
            return None

        zoom_delta = obj.get("zoom_delta", 0)
        if isinstance(zoom_delta, bool) or not isinstance(zoom_delta, int):
            return None
        if zoom_delta > MAX_ZOOM_DELTA:
            zoom_delta = MAX_ZOOM_DELTA
        elif zoom_delta < -MAX_ZOOM_DELTA:
            zoom_delta = -MAX_ZOOM_DELTA

        out_input = {
            "v": PROTOCOL_VERSION,
            "type": "input",
            "seq": seq,
            "ts": ts,
            "keys": keys,
            "gyro_dx": gyro_dx,
            "gyro_dy": gyro_dy,
            "gyro_on": gyro_on,
            "speed": speed,
            "look_hold_rmb": look_hold_rmb,
            "zoom_delta": zoom_delta,
        }
        code = _extract_code(obj)
        if code is not None:
            out_input["code"] = code
        return out_input

    if pkt_type == "action":
        seq = obj.get("seq")
        ts = obj.get("ts")
        action = obj.get("action")
        if not _is_non_negative_int(seq) or not _is_non_negative_int(ts):
            return None
        if not isinstance(action, str) or action not in ALLOWED_ACTIONS:
            return None
        out_action: dict[str, Any] = {
            "v": PROTOCOL_VERSION,
            "type": "action",
            "seq": seq,
            "ts": ts,
            "action": action,
        }
        aspect = obj.get("aspect")
        if isinstance(aspect, str) and aspect in ALLOWED_ASPECTS:
            out_action["aspect"] = aspect
        for axis_key in ("tx", "ty"):
            raw_coord = obj.get(axis_key)
            if not isinstance(raw_coord, bool) and isinstance(raw_coord, (int, float)):
                num_c = float(raw_coord)
                if math.isfinite(num_c):
                    out_action[axis_key] = max(0.05, min(0.95, num_c))
        code = _extract_code(obj)
        if code is not None:
            out_action["code"] = code
        return out_action

    if pkt_type == "ping":
        ts = obj.get("ts")
        if not _is_non_negative_int(ts):
            return None
        out_ping: dict[str, Any] = {"v": PROTOCOL_VERSION, "type": "ping", "ts": ts}
        code = _extract_code(obj)
        if code is not None:
            out_ping["code"] = code
        return out_ping

    if pkt_type == "bye":
        out_bye: dict[str, Any] = {"v": PROTOCOL_VERSION, "type": "bye"}
        code = _extract_code(obj)
        if code is not None:
            out_bye["code"] = code
        return out_bye

    return None


def encode_discover_ack(
    host_name: str,
    ip: str,
    control_port: int,
    roblox_focused: bool,
) -> bytes:
    payload = {
        "v": PROTOCOL_VERSION,
        "type": "discover_ack",
        "app": APP_ID,
        "name": host_name[:64],
        "ip": ip,
        "port": int(control_port),
        "roblox_focused": bool(roblox_focused),
    }
    return json.dumps(payload, separators=(",", ":")).encode("utf-8")


def encode_status(
    roblox_focused: bool,
    connected: bool,
    auto_freecam_triggered: bool,
    active_keys: list[str],
    ping_ts: int | None = None,
    message: str = "",
    recording: bool = False,
    last_media: dict[str, Any] | None = None,
    preview_url: str = "",
    roblox_running: bool = False,
    recording_busy: bool = False,
    rejected: str = "",
    ui_state: str = "",
    cam_rot: dict[str, float] | None = None,
    target: dict[str, Any] | None = None,
    scan: dict[str, Any] | None = None,
) -> bytes:
    payload: dict[str, Any] = {
        "v": PROTOCOL_VERSION,
        "type": "status",
        "roblox_focused": bool(roblox_focused),
        "roblox_running": bool(roblox_running),
        "connected": bool(connected),
        "auto_freecam_triggered": bool(auto_freecam_triggered),
        "recording": bool(recording),
        "recording_busy": bool(recording_busy),
        "keys": active_keys,
    }
    if ping_ts is not None:
        payload["ping_ts"] = int(ping_ts)
    if message:
        payload["message"] = message[:120]
    if last_media is not None:
        payload["last_media"] = last_media
    if preview_url:
        payload["preview_url"] = preview_url
    if rejected:
        payload["rejected"] = rejected[:32]
    if ui_state:
        payload["ui_state"] = ui_state[:24]
    if cam_rot is not None:
        payload["cam_rot"] = cam_rot
    if target is not None:
        payload["target"] = target
    if scan is not None:
        payload["scan"] = scan
    return json.dumps(payload, separators=(",", ":")).encode("utf-8")
