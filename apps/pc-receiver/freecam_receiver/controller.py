"""Stateful freecam controller enforcing Roblox focus isolation and heartbeat safety."""

from __future__ import annotations

import hmac
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .capture import capture_roblox_photo
from .media_hub import MediaHub
from .protocol import HEARTBEAT_TIMEOUT_SEC, generate_access_code
from .rotation_tracker import CameraRotationTracker
from .target_tracker import VisualTargetTracker
from .win32_input import InputDriver
from .window_focus import FocusInfo

MOVEMENT_KEYS = frozenset({"W", "A", "S", "D", "Q", "E"})
SPEED_GYRO_SCALE: dict[str, float] = {
    "slow": 0.45,
    "normal": 1.0,
    "fast": 1.65,
}
RMB_IDLE_RELEASE_SEC = 0.18
CHORD_HOLD_SEC = 0.035
REC_COOLDOWN_SEC = 1.5
REC_CHECK_DELAY_SEC = 2.0
REC_CHORD_GUARD_SEC = 0.35
ROLL_DOUBLE_TAP_GUARD_SEC = 0.55
ROTATION_POLL_SEC = 0.12
TARGET_POLL_SEC = 0.035
AUTO_UI_POLL_SEC = 0.85
AUTO_UI_FIX_COOLDOWN_SEC = 1.6
REC_POLL_SEC = 0.75


@dataclass(frozen=True)
class ControllerSnapshot:
    connected: bool
    client_id: str
    client_ip: str
    roblox_focused: bool
    active_window: str
    active_keys: tuple[str, ...]
    auto_freecam_enabled: bool
    look_hold_rmb: bool
    auto_freecam_triggered: bool
    recording: bool
    last_message: str
    cine_active: bool = False
    gyro_sensitivity: float = 1.0
    transport: str = "Idle"
    event_log: tuple[str, ...] = ()
    recording_busy: bool = False
    access_code: str = ""
    ui_state: str = "unknown"
    cam_rot: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    target_state: tuple[bool, float, float, float] = (False, 0.5, 0.5, 0.0)
    target_box: tuple[float, float] = (0.14, 0.16)
    target_vel: tuple[float, float] = (0.0, 0.0)
    target_mode: str = "idle"
    scan_points: tuple[tuple[float, float, float, float, bool], ...] = ()
    scan_inliers: int = 0
    scan_dir: str = "Diam"
    scan_div: float = 0.0
    scan_roll_delta: float = 0.0


class FreecamController:
    def __init__(
        self,
        driver: InputDriver,
        focus_checker: Callable[[], FocusInfo],
        auto_freecam_enabled: bool = True,
        look_hold_rmb: bool = True,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
        photo_capturer: Callable[[str], Path | None] = capture_roblox_photo,
        media_hub: MediaHub | None = None,
        on_media_ready: Callable[[], None] | None = None,
        access_code: str | None = None,
        ui_state_detector: Callable[[], str] | None = None,
        recording_detector: Callable[[], bool | None] | None = None,
        topmost_setter: Callable[[bool], bool] | None = None,
        frame_capturer: Callable[[], tuple[int, int, bytes] | None] | None = None,
        cursor_centerer: Callable[[], bool] | None = None,
    ) -> None:
        self._driver = driver
        self._focus_checker = focus_checker
        self._sleep = sleep_fn
        self._clock = clock_fn
        self._photo_capturer = photo_capturer
        self._media_hub = media_hub
        self._on_media_ready = on_media_ready
        self._access_code = (access_code or "").strip().upper()
        self._ui_state_detector = ui_state_detector
        self._recording_detector = recording_detector
        self._topmost_setter = topmost_setter
        self._frame_capturer = frame_capturer
        self._cursor_centerer = cursor_centerer
        self._topmost_applied = False
        self._rot_tracker = CameraRotationTracker()
        self._target_tracker = VisualTargetTracker()
        self._pending_lock_pos: tuple[float, float] | None = None
        self._tgt_acc_dx = 0.0
        self._tgt_acc_dy = 0.0
        self._tgt_prev_ex = 0.0
        self._tgt_prev_ey = 0.0
        self._last_rot_poll_at = -10.0
        self._last_rot_analyze_at = -10.0
        self._ui_state = "unknown"
        self._last_ui_poll_at = -10.0
        self._last_rec_poll_at = -10.0
        self._last_ui_fix_at = -10.0
        self._calibrating = False
        self._lock = threading.RLock()

        self._auto_freecam_enabled = auto_freecam_enabled
        self._look_hold_rmb = look_hold_rmb
        self._gyro_sensitivity = 1.0
        self._last_transport = "Idle"
        self._event_log: deque[str] = deque(maxlen=8)

        self._connected = False
        self._client_id = ""
        self._client_addr: tuple[str, int] | None = None
        self._last_packet_at = 0.0
        self._last_seq = -1
        self._session_auto_triggered = False
        self._recording = False
        self._recording_busy = False
        self._last_rec_toggle_at = -10.0
        self._rec_chord_guard_until = -10.0
        self._rec_wait_cancel = threading.Event()
        self._rec_started_at = 0.0
        self._cine_active = False

        self._held_keys: set[str] = set()
        self._roll_key_released_at: dict[str, float] = {"Z": -10.0, "C": -10.0}
        self._rmb_held = False
        self._last_gyro_move_at = 0.0
        self._acc_dx = 0.0
        self._acc_dy = 0.0

        self._last_focus = FocusInfo(is_roblox=False, title="", process_name="")
        self._last_message = "Menunggu koneksi dari HP"
        self._record_event_locked("Studio siap")
        self._cached_snapshot = self._build_snapshot_locked()

    @property
    def access_code(self) -> str:
        with self._lock:
            return self._access_code

    def verify_access_code(self, supplied: str | None) -> bool:
        with self._lock:
            expected = self._access_code
        if not expected:
            return True
        candidate = (supplied or "").strip().upper()
        if not candidate:
            return False
        return hmac.compare_digest(candidate.encode("utf-8"), expected.encode("utf-8"))

    def _set_topmost_locked(self, enabled: bool) -> None:
        if self._topmost_setter is None or self._topmost_applied == enabled:
            return
        self._topmost_applied = enabled
        self._topmost_setter(enabled)

    def _reset_target_gimbal_locked(self) -> None:
        self._tgt_acc_dx = 0.0
        self._tgt_acc_dy = 0.0
        self._tgt_prev_ex = 0.0
        self._tgt_prev_ey = 0.0

    def force_disconnect(self, reason: str = "Sesi diputus dari PC") -> None:
        with self._lock:
            self._rec_wait_cancel.set()
            self._recording_busy = False
            self._set_topmost_locked(False)
            self._target_tracker.unlock()
            self._pending_lock_pos = None
            self._reset_target_gimbal_locked()
            if self._connected or self._held_keys or self._rmb_held:
                self._release_all_locked(reason)
                self._record_event_locked(reason)
            self._connected = False
            self._client_id = ""
            self._client_addr = None
            self._last_transport = "Idle"
            self._session_auto_triggered = False
            self._cached_snapshot = self._build_snapshot_locked()

    def rotate_access_code(self) -> str:
        with self._lock:
            self._rec_wait_cancel.set()
            self._recording_busy = False
            self._set_topmost_locked(False)
            new_code = generate_access_code()
            self._access_code = new_code
            self._release_all_locked("Kode akses diperbarui")
            self._connected = False
            self._client_id = ""
            self._client_addr = None
            self._last_transport = "Idle"
            self._session_auto_triggered = False
            self._record_event_locked("Kode akses diperbarui")
            self._cached_snapshot = self._build_snapshot_locked()
            return new_code

    def _rejected_status_locked(self, reason: str, message: str, ping_ts: int | None = None) -> dict[str, Any]:
        out: dict[str, Any] = {
            "roblox_focused": self._last_focus.is_roblox,
            "connected": False,
            "auto_freecam_triggered": False,
            "recording": False,
            "recording_busy": False,
            "keys": [],
            "message": message,
            "rejected": reason,
        }
        if ping_ts is not None:
            out["ping_ts"] = ping_ts
        return out

    def _is_occupied_by_other_locked(self, addr: tuple[str, int], client_id: str, now: float) -> bool:
        if not self._connected:
            return False
        if (now - self._last_packet_at) > HEARTBEAT_TIMEOUT_SEC:
            if self._held_keys or self._rmb_held:
                self._release_all_locked("Timeout > 1 detik, semua tombol dilepas")
            self._connected = False
            self._client_id = ""
            self._client_addr = None
            self._session_auto_triggered = False
            return False
        if client_id and self._client_id:
            return client_id != self._client_id and addr != self._client_addr
        return self._client_addr is not None and addr != self._client_addr

    def _record_event_locked(self, message: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        self._event_log.append(f"{stamp} {message}")

    def set_gyro_sensitivity(self, value: float) -> None:
        with self._lock:
            self._gyro_sensitivity = max(0.2, min(3.0, float(value)))
            self._cached_snapshot = self._build_snapshot_locked()

    def set_transport(self, name: str) -> None:
        with self._lock:
            self._last_transport = name
            self._cached_snapshot = self._build_snapshot_locked()

    def set_on_media_ready(self, callback: Callable[[], None] | None) -> None:
        with self._lock:
            self._on_media_ready = callback

    def set_auto_freecam(self, enabled: bool) -> None:
        with self._lock:
            self._auto_freecam_enabled = bool(enabled)

    def set_look_hold_rmb(self, enabled: bool) -> None:
        with self._lock:
            self._look_hold_rmb = bool(enabled)
            if not enabled and self._rmb_held:
                self._driver.mouse_right_up()
                self._rmb_held = False

    def _release_all_locked(self, reason: str = "") -> None:
        self._driver.release_all()
        self._held_keys.clear()
        self._rmb_held = False
        self._acc_dx = 0.0
        self._acc_dy = 0.0
        if reason:
            self._last_message = reason

    def release_all(self, reason: str = "Semua tombol dilepas") -> None:
        with self._lock:
            self._release_all_locked(reason)
            self._cached_snapshot = self._build_snapshot_locked()

    def _trigger_freecam_chord_locked(self) -> None:
        self._driver.key_down("LSHIFT")
        self._driver.key_down("P")
        self._sleep(CHORD_HOLD_SEC)
        self._driver.key_up("P")
        self._driver.key_up("LSHIFT")

    def _trigger_cine_chord_locked(self) -> None:
        self._driver.key_down("LSHIFT")
        self._driver.key_down("L")
        self._sleep(CHORD_HOLD_SEC)
        self._driver.key_up("L")
        self._driver.key_up("LSHIFT")

    def _tap_key_locked(self, key: str) -> None:
        self._driver.key_down(key)
        self._sleep(CHORD_HOLD_SEC)
        self._driver.key_up(key)

    def _run_pitch_calibration_locked(self) -> None:
        # Reset roll to 0 via intentional double-tap Z, then sweep +-90 degree vertical stops.
        self._tap_key_locked("Z")
        self._sleep(0.08)
        self._tap_key_locked("Z")
        self._sleep(0.10)
        if not self._rmb_held:
            self._driver.mouse_right_down()
            self._rmb_held = True
        for _ in range(30):
            self._driver.mouse_move_relative(0, -35)
            self._sleep(0.01)
        self._sleep(0.12)
        for _ in range(60):
            self._driver.mouse_move_relative(0, 35)
            self._sleep(0.01)
        self._sleep(0.12)
        for _ in range(30):
            self._driver.mouse_move_relative(0, -35)
            self._sleep(0.01)
        self._driver.mouse_right_up()
        self._rmb_held = False
        self._last_packet_at = self._clock()

    def _apply_focus_locked(self, info: FocusInfo) -> bool:
        self._last_focus = info
        if not info.is_roblox:
            if self._held_keys or self._rmb_held:
                self._release_all_locked("Roblox tidak fokus, input ditahan")
            else:
                self._last_message = "Roblox tidak fokus"
        return info.is_roblox

    def _update_focus_locked(self) -> bool:
        return self._apply_focus_locked(self._focus_checker())

    def _reconcile_keys_locked(self, desired: set[str]) -> None:
        now = self._clock()
        self._rot_tracker.on_roll_keys(self._held_keys, now)
        for key in list(self._held_keys - desired):
            self._driver.key_up(key)
            self._held_keys.discard(key)
            if key in self._roll_key_released_at:
                self._roll_key_released_at[key] = now
        for key in desired - self._held_keys:
            # Block rapid re-press of Z/C so CDID never interprets gyro jitter as double-tap reset.
            if key in self._roll_key_released_at:
                if (now - self._roll_key_released_at[key]) < ROLL_DOUBLE_TAP_GUARD_SEC:
                    continue
            self._driver.key_down(key)
            self._held_keys.add(key)
        self._rot_tracker.on_roll_keys(self._held_keys, now)

    def handle_hello(self, pkt: dict[str, Any], addr: tuple[str, int]) -> dict[str, Any]:
        info = self._focus_checker()
        with self._lock:
            now = self._clock()
            if not self.verify_access_code(pkt.get("code")):
                return self._rejected_status_locked("invalid_code", "Kode akses tidak valid")
            client_id = pkt["client_id"]
            if self._is_occupied_by_other_locked(addr, client_id, now):
                self._record_event_locked(f"Ditolak (sesi penuh): {addr[0]}")
                return self._rejected_status_locked("session_full", "Maksimal 1 sesi aktif")
            is_new_session = (not self._connected) or (self._client_id != client_id)

            self._connected = True
            self._client_id = client_id
            self._client_addr = addr
            self._last_packet_at = now
            if is_new_session:
                self._last_seq = -1
                self._session_auto_triggered = False

            if "auto_freecam" in pkt:
                self._auto_freecam_enabled = pkt["auto_freecam"]
            if "look_hold_rmb" in pkt:
                self._look_hold_rmb = pkt["look_hold_rmb"]

            focused = self._apply_focus_locked(info)
            if focused and self._auto_freecam_enabled and not self._session_auto_triggered:
                self._trigger_freecam_chord_locked()
                self._session_auto_triggered = True
                self._last_message = "Terhubung, Shift+P dikirim sekali"
            elif focused:
                self._last_message = "Terhubung dan siap mengontrol"
            else:
                self._last_message = "Terhubung, fokuskan window Roblox"
            if is_new_session:
                self._record_event_locked(f"HP terhubung ({addr[0]})")

            return self._status_dict_locked()

    def handle_input(self, pkt: dict[str, Any], addr: tuple[str, int]) -> dict[str, Any] | None:
        info = self._focus_checker()
        with self._lock:
            now = self._clock()
            if not self.verify_access_code(pkt.get("code")):
                return self._rejected_status_locked("invalid_code", "Kode akses tidak valid")
            if self._is_occupied_by_other_locked(addr, "", now):
                return self._rejected_status_locked("session_full", "Maksimal 1 sesi aktif")
            seq = pkt["seq"]
            if self._connected and self._client_addr == addr and seq <= self._last_seq:
                if self._last_seq - seq < 1000:
                    return None
            self._last_seq = seq
            self._connected = True
            self._client_addr = addr
            self._last_packet_at = now

            if not self._apply_focus_locked(info):
                return self._status_dict_locked()

            # Pause keys and RMB briefly while Win+Alt+R fires so chords never collide.
            if now < self._rec_chord_guard_until:
                return self._status_dict_locked()

            self._last_message = "Mengontrol Roblox"
            speed = pkt["speed"]
            desired = set(pkt["keys"])
            # Holding Left Shift slows Roblox Freecam movement for cinematic dolly shots.
            if speed == "slow" and (desired & MOVEMENT_KEYS):
                desired.add("LSHIFT")
            self._reconcile_keys_locked(desired)

            zoom_delta = pkt.get("zoom_delta", 0)
            if zoom_delta:
                self._driver.mouse_wheel(zoom_delta)

            gyro_on = pkt["gyro_on"]
            use_rmb = self._look_hold_rmb and pkt["look_hold_rmb"]
            if gyro_on:
                # Hold RMB continuously while gyro is active to prevent choppy camera release flicker.
                if use_rmb and not self._rmb_held:
                    if self._cursor_centerer is not None:
                        self._cursor_centerer()
                    self._driver.mouse_right_down()
                    self._rmb_held = True
                # Keep 1:1 wrist rotation decoupled from movement speed mode.
                scale = self._gyro_sensitivity
                dx = pkt["gyro_dx"] * scale
                dy = pkt["gyro_dy"] * scale
                if dx != 0.0 or dy != 0.0:
                    self._last_gyro_move_at = now
                    self._acc_dx += dx
                    self._acc_dy += dy
                    ix = int(self._acc_dx)
                    iy = int(self._acc_dy)
                    if ix != 0 or iy != 0:
                        self._acc_dx -= ix
                        self._acc_dy -= iy
                        self._driver.mouse_move_relative(ix, iy)
                        self._rot_tracker.on_mouse_delta(ix, iy)
                        if self._target_tracker.locked:
                            self._target_tracker.on_camera_pan(
                                ix,
                                iy,
                                self._rot_tracker.deg_per_px_x,
                                self._rot_tracker.deg_per_px_y,
                            )
            elif self._rmb_held:
                self._driver.mouse_right_up()
                self._rmb_held = False
                self._acc_dx = 0.0
                self._acc_dy = 0.0

            return self._status_dict_locked()

    def handle_action(self, pkt: dict[str, Any], addr: tuple[str, int]) -> dict[str, Any]:
        action = pkt["action"]
        with self._lock:
            now_check = self._clock()
            if not self.verify_access_code(pkt.get("code")):
                return self._rejected_status_locked("invalid_code", "Kode akses tidak valid")
            if self._is_occupied_by_other_locked(addr, "", now_check):
                return self._rejected_status_locked("session_full", "Maksimal 1 sesi aktif")
        if action == "start_cine":
            from .window_focus import focus_roblox_window

            focus_roblox_window()
            self._sleep(0.18)
        info = self._focus_checker() if action != "release_all" else None
        if action == "stop_cine" and self._cine_active and self._ui_state_detector is not None and (info is None or not info.is_roblox):
            from .window_focus import focus_roblox_window

            focus_roblox_window()
            self._sleep(0.12)
            info = self._focus_checker()
        with self._lock:
            now = self._clock()
            self._connected = True
            self._client_addr = addr
            self._last_packet_at = now

            if action == "release_all":
                self._release_all_locked("Semua tombol dilepas")
                return self._status_dict_locked()

            if action == "stop_cine":
                self._release_all_locked("Cine dihentikan")
                self._target_tracker.unlock()
                self._pending_lock_pos = None
                self._reset_target_gimbal_locked()
                if info is not None and info.is_roblox:
                    if self._ui_state_detector is not None:
                        for _attempt in range(3):
                            st_now = self._ui_state_detector()
                            self._ui_state = st_now
                            if st_now == "freecam_off":
                                break
                            if st_now == "menu_open":
                                self._tap_key_locked("ESC")
                                self._sleep(0.18)
                                continue
                            self._trigger_cine_chord_locked()
                            self._sleep(0.24)
                    elif self._cine_active:
                        self._trigger_cine_chord_locked()
                self._set_topmost_locked(False)
                self._cine_active = False
                self._ui_state = "freecam_off"
                return self._status_dict_locked()

            if info is not None and not self._apply_focus_locked(info):
                return self._status_dict_locked()

            if action == "start_cine":
                self._rot_tracker.reset()
                self._set_topmost_locked(True)
                if self._ui_state_detector is not None:
                    st_now = self._ui_state_detector()
                    self._ui_state = st_now
                    if st_now == "menu_open":
                        self._tap_key_locked("ESC")
                        self._sleep(0.22)
                        st_now = self._ui_state_detector()
                        self._ui_state = st_now
                    if st_now == "freecam_on":
                        self._cine_active = True
                        self._session_auto_triggered = True
                        self._last_message = "Cine aktif"
                        self._record_event_locked("Cine sudah aktif")
                    else:
                        self._trigger_cine_chord_locked()
                        self._cine_active = True
                        self._ui_state = "freecam_on"
                        self._session_auto_triggered = True
                        self._last_message = "Cine aktif (Shift+L)"
                        self._record_event_locked("Cine aktif (Shift+L)")
                else:
                    self._trigger_cine_chord_locked()
                    self._cine_active = True
                    self._session_auto_triggered = True
                    self._last_message = "Cine aktif (Shift+L)"
                    self._record_event_locked("Cine aktif (Shift+L)")
            elif action == "reset_cine":
                self._release_all_locked("Reset Cine (Shift+L x2)")
                self._rot_tracker.reset()
                self._target_tracker.unlock()
                self._pending_lock_pos = None
                self._reset_target_gimbal_locked()
                self._set_topmost_locked(True)
                self._trigger_cine_chord_locked()
                self._sleep(0.18)
                self._trigger_cine_chord_locked()
                self._cine_active = True
                self._record_event_locked("Reset Cine (Shift+L x2)")
            elif action == "calibrate_pitch":
                self._calibrating = True
                try:
                    self._run_pitch_calibration_locked()
                finally:
                    self._calibrating = False
                self._rot_tracker.reset()
                self._last_message = "Kalibrasi 90° selesai"
                self._record_event_locked("Kalibrasi 90° selesai")
            elif action == "toggle_freecam":
                self._trigger_freecam_chord_locked()
                self._session_auto_triggered = True
                self._last_message = "Toggle freecam (Shift+P)"
                self._record_event_locked("Toggle Freecam (Shift+P)")
            elif action == "reset_roll_r":
                if "Z" in self._held_keys or "C" in self._held_keys:
                    for rk in ("Z", "C"):
                        if rk in self._held_keys:
                            self._driver.key_up(rk)
                            self._held_keys.discard(rk)
                    self._sleep(0.06)
                self._tap_key_locked("Z")
                self._sleep(0.08)
                self._tap_key_locked("Z")
                self._roll_key_released_at["Z"] = self._clock()
                self._rot_tracker.reset(yaw=False, pitch=False, roll=True)
                self._last_message = "Reset roll (Z x2)"
            elif action == "reset_roll_x":
                self._tap_key_locked("X")
                self._rot_tracker.reset(yaw=False, pitch=False, roll=True)
                self._last_message = "Reset roll (X)"
            elif action == "lock_target":
                tx = max(0.05, min(0.95, float(pkt.get("tx", 0.5))))
                ty = max(0.05, min(0.95, float(pkt.get("ty", 0.5))))
                self._reset_target_gimbal_locked()
                frame = self._frame_capturer() if self._frame_capturer is not None else None
                if frame is not None:
                    fw, fh, frgb = frame
                    if self._target_tracker.lock_on_rgb(fw, fh, frgb, tx, ty):
                        self._pending_lock_pos = None
                        self._last_message = "Target terkunci"
                        self._record_event_locked("Target terkunci")
                    else:
                        self._pending_lock_pos = (tx, ty)
                else:
                    self._pending_lock_pos = (tx, ty)
                    self._last_message = "Menunggu frame target..."
            elif action == "unlock_target":
                self._target_tracker.unlock()
                self._pending_lock_pos = None
                self._reset_target_gimbal_locked()
                self._last_message = "Target dilepas"
                self._record_event_locked("Target dilepas")
            elif action == "speed_step_up":
                self._driver.mouse_wheel(1)
                self._last_message = "Kecepatan naik"
            elif action == "speed_step_down":
                self._driver.mouse_wheel(-1)
                self._last_message = "Kecepatan turun"
            elif action == "capture_photo":
                aspect = str(pkt.get("aspect", "16:9"))
                saved = self._photo_capturer(aspect)
                if saved is not None:
                    if self._media_hub is not None:
                        self._media_hub.register("photo", saved)
                    self._last_message = f"Foto: {saved.name}"
                    self._record_event_locked(f"Foto: {saved.name}")
                else:
                    self._last_message = "Gagal ambil foto"
                    self._record_event_locked("Gagal ambil foto")
            elif action == "toggle_video":
                if self._recording_busy or (now - self._last_rec_toggle_at) < REC_COOLDOWN_SEC:
                    self._last_message = "Menunggu status rekam..."
                    return self._status_dict_locked()
                self._last_rec_toggle_at = now
                self._recording_busy = True
                target_rec = not self._recording
                self._rec_wait_cancel.clear()

                if self._recording_detector is None or self._sleep is not time.sleep:
                    if self._held_keys or self._rmb_held:
                        self._release_all_locked()
                    self._driver.send_win_alt_r()
                    if self._recording_detector is not None:
                        detected = self._recording_detector()
                        if detected is not None:
                            self._apply_recording_state_locked(detected)
                    else:
                        self._recording = target_rec
                        if target_rec:
                            self._rec_started_at = time.time()
                            self._last_message = "Merekam video"
                            self._record_event_locked("Mulai rekam video")
                        else:
                            self._last_message = "Video berhenti"
                            self._record_event_locked("Stop rekam video")
                            hub = self._media_hub
                            cb = self._on_media_ready
                            if hub is not None:
                                def _on_found(item) -> None:
                                    with self._lock:
                                        self._last_message = f"Video: {item.name}"
                                    if cb is not None:
                                        cb()

                                hub.watch_new_video(self._rec_started_at, _on_found)
                    self._recording_busy = False
                    return self._status_dict_locked()

                self._last_message = "Memulai rekam..." if target_rec else "Menghentikan rekam..."
                self._record_event_locked("Menunggu rekam mulai..." if target_rec else "Menunggu rekam berhenti...")

                def _wait_recording_confirm() -> None:
                    from .window_focus import focus_roblox_window

                    with self._lock:
                        if self._rec_wait_cancel.is_set() or not self._connected:
                            self._recording_busy = False
                            self._cached_snapshot = self._build_snapshot_locked()
                            return
                    focus_roblox_window()
                    self._sleep(0.08)
                    with self._lock:
                        if self._rec_wait_cancel.is_set() or not self._connected:
                            self._recording_busy = False
                            self._cached_snapshot = self._build_snapshot_locked()
                            return
                        if self._held_keys or self._rmb_held:
                            self._release_all_locked()
                        self._rec_chord_guard_until = self._clock() + REC_CHORD_GUARD_SEC
                        self._driver.send_win_alt_r()

                    while not self._rec_wait_cancel.wait(REC_CHECK_DELAY_SEC):
                        with self._lock:
                            connected_now = self._connected
                            detector = self._recording_detector
                        if not connected_now:
                            break
                        detected = detector() if detector is not None else None
                        if detected is not None and detected == target_rec:
                            with self._lock:
                                self._apply_recording_state_locked(target_rec)
                                self._recording_busy = False
                                self._cached_snapshot = self._build_snapshot_locked()
                            cb_done = self._on_media_ready
                            if cb_done is not None:
                                cb_done()
                            return
                    with self._lock:
                        self._recording_busy = False
                        self._cached_snapshot = self._build_snapshot_locked()

                threading.Thread(target=_wait_recording_confirm, name="fc-rec-wait", daemon=True).start()

            return self._status_dict_locked()

    def handle_ping(self, pkt: dict[str, Any], addr: tuple[str, int]) -> dict[str, Any]:
        info = self._focus_checker()
        with self._lock:
            now = self._clock()
            if not self.verify_access_code(pkt.get("code")):
                return self._rejected_status_locked("invalid_code", "Kode akses tidak valid", ping_ts=pkt["ts"])
            if self._is_occupied_by_other_locked(addr, "", now):
                return self._rejected_status_locked("session_full", "Maksimal 1 sesi aktif", ping_ts=pkt["ts"])
            if self._connected and self._client_addr == addr:
                self._last_packet_at = now
            self._apply_focus_locked(info)
            status = self._status_dict_locked()
            status["ping_ts"] = pkt["ts"]
            return status

    def handle_bye(self, addr: tuple[str, int]) -> dict[str, Any]:
        with self._lock:
            if self._client_addr == addr or self._client_addr is None:
                self._rec_wait_cancel.set()
                self._recording_busy = False
                self._set_topmost_locked(False)
                self._target_tracker.unlock()
                self._pending_lock_pos = None
                self._reset_target_gimbal_locked()
                self._release_all_locked("HP terputus, semua tombol dilepas")
                self._connected = False
                self._client_id = ""
                self._client_addr = None
                self._session_auto_triggered = False
            return self._status_dict_locked()

    def tick_watchdog(self) -> bool:
        """Release all keys on timeout or lost Roblox focus; auto-manage CDID menu/freecam state."""
        # Query Win32 foreground process & UI state outside _lock so GUI snapshot() never stalls.
        info = self._focus_checker()
        now_pre = self._clock()
        polled_ui: str | None = None
        if (
            self._ui_state_detector is not None
            and info.is_roblox
            and not self._calibrating
            and (now_pre - self._last_ui_poll_at) >= AUTO_UI_POLL_SEC
        ):
            self._last_ui_poll_at = now_pre
            polled_ui = self._ui_state_detector()

        polled_rec: bool | None = None
        if (
            self._recording_detector is not None
            and info.is_roblox
            and not self._calibrating
            and not self._recording_busy
            and (now_pre - self._last_rec_poll_at) >= REC_POLL_SEC
        ):
            self._last_rec_poll_at = now_pre
            polled_rec = self._recording_detector()

        polled_frame: tuple[int, int, bytes] | None = None
        poll_interval = (
            TARGET_POLL_SEC
            if (self._target_tracker.locked or self._pending_lock_pos is not None)
            else ROTATION_POLL_SEC
        )
        if (
            self._frame_capturer is not None
            and not self._calibrating
            and (now_pre - self._last_rot_poll_at) >= poll_interval
        ):
            self._last_rot_poll_at = now_pre
            polled_frame = self._frame_capturer()

        with self._lock:
            now = self._clock()
            changed = False
            prev_focused = self._last_focus.is_roblox
            self._last_focus = info

            if polled_ui is not None and polled_ui != self._ui_state:
                self._ui_state = polled_ui
                changed = True

            if polled_rec is not None and polled_rec != self._recording:
                self._apply_recording_state_locked(polled_rec)
                changed = True

            if polled_frame is not None:
                fw, fh, frgb = polled_frame
                self._rot_tracker.on_roll_keys(self._held_keys, now)
                if (now - self._last_rot_analyze_at) >= 0.10:
                    self._last_rot_analyze_at = now
                    prev_rot = self._rot_tracker.snapshot()
                    new_rot = self._rot_tracker.analyze_rgb_frame(fw, fh, frgb, now)
                    if new_rot != prev_rot:
                        changed = True

                if self._pending_lock_pos is not None:
                    lx, ly = self._pending_lock_pos
                    if self._target_tracker.lock_on_rgb(fw, fh, frgb, lx, ly):
                        self._pending_lock_pos = None
                        self._reset_target_gimbal_locked()
                        self._last_message = "Target terkunci"
                        self._record_event_locked("Target terkunci")
                        changed = True
                elif self._target_tracker.locked and info.is_roblox and self._cine_active and not self._calibrating:
                    prev_tgt = self._target_tracker.snapshot()
                    err_x, err_y, conf, active_lock = self._target_tracker.update_rgb(fw, fh, frgb)
                    mode = self._target_tracker.state
                    vx = self._target_tracker.vx
                    vy = self._target_tracker.vy

                    def _shape_err(err: float) -> float:
                        ae = abs(err)
                        if ae <= 0.008:
                            return 0.0
                        if ae < 0.04:
                            norm = (ae - 0.008) / 0.032
                            return (1.0 if err > 0.0 else -1.0) * (norm ** 1.6) * 0.04
                        return err

                    cmd_x = 0.0
                    cmd_y = 0.0
                    if active_lock and mode == "locked" and conf >= 0.24:
                        sx = _shape_err(err_x)
                        sy = _shape_err(err_y)
                        fx = sx * 145.0 + (err_x - self._tgt_prev_ex) * 32.0 + vx * 105.0
                        fy = sy * 118.0 + (err_y - self._tgt_prev_ey) * 26.0 + vy * 82.0
                        cmd_x = max(-28.0, min(28.0, fx))
                        cmd_y = max(-22.0, min(22.0, fy))
                        self._tgt_prev_ex = err_x
                        self._tgt_prev_ey = err_y
                    elif active_lock and mode == "coasting":
                        cmd_x = max(-12.0, min(12.0, vx * 65.0))
                        cmd_y = max(-12.0, min(12.0, vy * 50.0))
                    elif not active_lock:
                        self._reset_target_gimbal_locked()

                    if cmd_x != 0.0 or cmd_y != 0.0:
                        self._tgt_acc_dx += cmd_x
                        self._tgt_acc_dy += cmd_y
                        ix = int(self._tgt_acc_dx)
                        iy = int(self._tgt_acc_dy)
                        if ix != 0 or iy != 0:
                            self._tgt_acc_dx -= ix
                            self._tgt_acc_dy -= iy
                            if self._look_hold_rmb and not self._rmb_held:
                                if self._cursor_centerer is not None:
                                    self._cursor_centerer()
                                self._driver.mouse_right_down()
                                self._rmb_held = True
                            self._driver.mouse_move_relative(ix, iy)
                            self._rot_tracker.on_mouse_delta(ix, iy)
                            self._target_tracker.on_camera_pan(
                                ix,
                                iy,
                                self._rot_tracker.deg_per_px_x,
                                self._rot_tracker.deg_per_px_y,
                            )
                    if self._target_tracker.snapshot() != prev_tgt:
                        changed = True

            if self._connected and (now - self._last_packet_at) > HEARTBEAT_TIMEOUT_SEC:
                self._rec_wait_cancel.set()
                self._recording_busy = False
                self._set_topmost_locked(False)
                self._target_tracker.unlock()
                self._pending_lock_pos = None
                self._reset_target_gimbal_locked()
                self._release_all_locked("Timeout > 1 detik, semua tombol dilepas")
                self._record_event_locked("Timeout, semua tombol dilepas")
                self._connected = False
                self._client_id = ""
                self._client_addr = None
                self._last_transport = "Idle"
                self._session_auto_triggered = False
                self._cached_snapshot = self._build_snapshot_locked()
                return True

            if self._cine_active and self._connected and info.is_roblox and not self._topmost_applied:
                self._set_topmost_locked(True)

            if self._held_keys or self._rmb_held:
                if not info.is_roblox:
                    self._release_all_locked("Roblox tidak fokus, input ditahan")
                    changed = True
            elif prev_focused != info.is_roblox:
                changed = True

            if (
                polled_ui is not None
                and info.is_roblox
                and self._connected
                and self._cine_active
                and not self._calibrating
                and (now - self._last_ui_fix_at) >= AUTO_UI_FIX_COOLDOWN_SEC
            ):
                if polled_ui == "menu_open":
                    if self._held_keys or self._rmb_held:
                        self._release_all_locked("Menu terbuka")
                    self._tap_key_locked("ESC")
                    self._last_ui_fix_at = now
                    self._record_event_locked("Menu -> ESC")
                    changed = True
                elif polled_ui == "freecam_off":
                    if self._held_keys or self._rmb_held:
                        self._release_all_locked("Freecam mati")
                    self._trigger_cine_chord_locked()
                    self._last_ui_fix_at = now
                    self._ui_state = "freecam_on"
                    self._record_event_locked("Freecam mati -> Shift+L")
                    changed = True

            self._cached_snapshot = self._build_snapshot_locked()
            return changed

    def _apply_recording_state_locked(self, active: bool) -> None:
        if active == self._recording:
            return
        self._recording = active
        if active:
            self._rec_started_at = time.time()
            self._last_message = "Merekam video"
            self._record_event_locked("Rekam aktif (terdeteksi layar)")
        else:
            self._last_message = "Video berhenti"
            self._record_event_locked("Rekam berhenti (terdeteksi layar)")
            hub = self._media_hub
            cb = self._on_media_ready
            if hub is not None:
                def _on_found(item) -> None:
                    with self._lock:
                        self._last_message = f"Video: {item.name}"
                    if cb is not None:
                        cb()

                hub.watch_new_video(self._rec_started_at, _on_found)

    def _status_dict_locked(self) -> dict[str, Any]:
        self._cached_snapshot = self._build_snapshot_locked()
        return {
            "roblox_focused": self._last_focus.is_roblox,
            "connected": self._connected,
            "auto_freecam_triggered": self._session_auto_triggered,
            "recording": self._recording,
            "recording_busy": self._recording_busy,
            "keys": sorted(self._held_keys),
            "message": self._last_message,
            "ui_state": self._ui_state,
            "cam_rot": self._rot_tracker.snapshot(),
            "target": self._target_tracker.snapshot(),
            "scan": {
                "inliers": self._rot_tracker.scan_inliers,
                "dir": self._rot_tracker.scan_dir,
                "div": round(self._rot_tracker.scan_div, 4),
                "pts": [
                    [p[0], p[1], p[2], p[3], 1 if p[4] else 0]
                    for p in self._rot_tracker.scan_points[:180]
                ],
            },
        }

    def _build_snapshot_locked(self) -> ControllerSnapshot:
        client_ip = self._client_addr[0] if self._client_addr else ""
        rot = self._rot_tracker.snapshot()
        tgt = self._target_tracker.snapshot()
        scn = self._rot_tracker.scan_snapshot()
        return ControllerSnapshot(
            connected=self._connected,
            client_id=self._client_id,
            client_ip=client_ip,
            roblox_focused=self._last_focus.is_roblox,
            active_window=self._last_focus.process_name or self._last_focus.title or "-",
            active_keys=tuple(sorted(self._held_keys)),
            auto_freecam_enabled=self._auto_freecam_enabled,
            look_hold_rmb=self._look_hold_rmb,
            auto_freecam_triggered=self._session_auto_triggered,
            recording=self._recording,
            last_message=self._last_message,
            cine_active=self._cine_active,
            gyro_sensitivity=self._gyro_sensitivity,
            transport=self._last_transport,
            event_log=tuple(self._event_log),
            recording_busy=self._recording_busy,
            access_code=self._access_code,
            ui_state=self._ui_state,
            cam_rot=(rot["yaw"], rot["pitch"], rot["roll"], rot["conf"]),
            target_state=(bool(tgt["locked"]), float(tgt["x"]), float(tgt["y"]), float(tgt["conf"])),
            target_box=(float(tgt["w"]), float(tgt["h"])),
            target_vel=(float(tgt["vx"]), float(tgt["vy"])),
            target_mode=str(tgt["state"]),
            scan_points=scn["points"],
            scan_inliers=int(scn["inliers"]),
            scan_dir=str(scn["dir"]),
            scan_div=float(scn.get("div", 0.0)),
            scan_roll_delta=float(scn.get("roll_delta", 0.0)),
        )

    def snapshot(self) -> ControllerSnapshot:
        # Lock-free read so the Tk UI thread can never deadlock with input threads.
        return self._cached_snapshot
