"""Click-through, capture-excluded transparent CDID scanner overlay rendered directly over Roblox."""

from __future__ import annotations

import math
import sys
from typing import Any

from .controller import ControllerSnapshot
from .window_focus import get_roblox_window_rect

TRANSPARENT_KEY = "#010203"
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
WDA_EXCLUDEFROMCAPTURE = 0x00000011
HWND_TOPMOST = -1
SWP_NOACTIVATE = 0x0010


class RobloxScannerOverlay:
    """Transparent, click-through HUD overlay drawn directly on top of the Roblox window."""

    def __init__(self, root: Any) -> None:
        self._root = root
        self._is_windows = sys.platform == "win32"
        self._win: Any = None
        self._canvas: Any = None
        self._hwnd = 0
        self._last_rect: tuple[int, int, int, int] | None = None
        self._visible = False
        self._tick = 0

    def _ensure_window(self) -> bool:
        if not self._is_windows or self._root is None:
            return False
        if self._win is not None:
            return True
        import tkinter as tk

        win = tk.Toplevel(self._root)
        win.overrideredirect(True)
        win.configure(bg=TRANSPARENT_KEY)
        win.attributes("-topmost", True)
        try:
            win.attributes("-transparentcolor", TRANSPARENT_KEY)
        except Exception:
            win.destroy()
            return False

        canvas = tk.Canvas(win, bg=TRANSPARENT_KEY, highlightthickness=0, bd=0)
        canvas.pack(fill="both", expand=True)
        win.update_idletasks()

        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.WinDLL("user32", use_last_error=True)
            hwnd = int(user32.GetParent(win.winfo_id()) or win.winfo_id())
            ex_style = int(user32.GetWindowLongW(hwnd, GWL_EXSTYLE))
            new_style = ex_style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_style)
            # Exclude overlay from BitBlt/screencapture so scanner & recordings never see it.
            user32.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
            user32.SetWindowDisplayAffinity.restype = wintypes.BOOL
            user32.SetWindowDisplayAffinity(wintypes.HWND(hwnd), wintypes.DWORD(WDA_EXCLUDEFROMCAPTURE))
            self._hwnd = hwnd
        except Exception:
            self._hwnd = 0

        self._win = win
        self._canvas = canvas
        self._visible = True
        return True

    def _set_topmost_rect(self, x: int, y: int, w: int, h: int) -> None:
        if not self._is_windows or not self._hwnd:
            return
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.WinDLL("user32", use_last_error=True)
            user32.SetWindowPos.argtypes = [
                wintypes.HWND,
                wintypes.HWND,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                wintypes.UINT,
            ]
            user32.SetWindowPos.restype = wintypes.BOOL
            user32.SetWindowPos(
                wintypes.HWND(self._hwnd),
                wintypes.HWND(HWND_TOPMOST),
                x,
                y,
                w,
                h,
                SWP_NOACTIVATE,
            )
        except Exception:
            pass

    def hide(self) -> None:
        if self._win is not None and self._visible:
            try:
                self._win.withdraw()
            except Exception:
                pass
            self._visible = False

    def update(self, snap: ControllerSnapshot, enabled: bool) -> None:
        if not enabled or not self._is_windows:
            self.hide()
            return
        rect = get_roblox_window_rect()
        if rect is None:
            self.hide()
            return
        if not self._ensure_window():
            return

        x, y, w, h = rect
        win = self._win
        canvas = self._canvas
        self._tick += 1

        if not self._visible:
            win.deiconify()
            self._visible = True
            self._last_rect = None

        if rect != self._last_rect:
            self._last_rect = rect
            win.geometry(f"{w}x{h}+{x}+{y}")
            self._set_topmost_rect(x, y, w, h)
        elif self._tick % 20 == 0:
            self._set_topmost_rect(x, y, w, h)

        canvas.delete("all")
        ok = "#10B981"
        warn = "#F59E0B"
        accent = "#5C9DFF"
        bg = "#0D0E10"
        fg = "#F8FAFC"
        sub = "#CBD5E1"

        # Long, sharp CDID scan vectors and dots directly over the game window (up to 240 points).
        if snap.scan_points:
            for nx, ny, ux, vy, is_inlier in snap.scan_points:
                px = nx * w
                py = ny * h
                if is_inlier:
                    mag = math.hypot(ux, vy)
                    if mag > 0.06:
                        vx_e = px + max(-130.0, min(130.0, ux * 11.0))
                        vy_e = py + max(-130.0, min(130.0, vy * 11.0))
                        canvas.create_line(px, py, vx_e, vy_e, fill=ok, width=2)
                        canvas.create_oval(vx_e - 2.2, vy_e - 2.2, vx_e + 2.2, vy_e + 2.2, fill=ok, outline="")
                    canvas.create_oval(px - 3.0, py - 3.0, px + 3.0, py + 3.0, fill=ok, outline="")
                else:
                    canvas.create_oval(px - 2.0, py - 2.0, px + 2.0, py + 2.0, fill=warn, outline="")

        # Artificial horizon roll line near bottom-center.
        cx = w * 0.5
        hy = h - 64.0
        half_len = min(140.0, w * 0.16)
        roll_rad = math.radians(snap.cam_rot[2])
        hx = math.cos(roll_rad) * half_len
        hd = math.sin(roll_rad) * half_len
        canvas.create_line(cx - hx, hy - hd, cx + hx, hy + hd, fill=accent, width=2, dash=(6, 4))
        canvas.create_line(cx - 8, hy, cx + 8, hy, fill=sub, width=1)
        canvas.create_line(cx, hy - 8, cx, hy + 8, fill=sub, width=1)

        # Auto Fokus corner-bracket box directly over the locked subject in-game.
        if snap.target_state[0]:
            tx = snap.target_state[1] * w
            ty = snap.target_state[2] * h
            bw = max(56.0, snap.target_box[0] * w)
            bh = max(56.0, snap.target_box[1] * h)
            hw = bw * 0.5
            hh = bh * 0.5
            bk = max(12.0, min(24.0, min(bw, bh) * 0.25))
            af_color = ok if snap.target_mode == "locked" else warn
            canvas.create_line(tx - hw, ty - hh + bk, tx - hw, ty - hh, tx - hw + bk, ty - hh, fill=af_color, width=3)
            canvas.create_line(tx + hw - bk, ty - hh, tx + hw, ty - hh, tx + hw, ty - hh + bk, fill=af_color, width=3)
            canvas.create_line(tx - hw, ty + hh - bk, tx - hw, ty + hh, tx - hw + bk, ty + hh, fill=af_color, width=3)
            canvas.create_line(tx + hw - bk, ty + hh, tx + hw, ty + hh, tx + hw, ty + hh - bk, fill=af_color, width=3)
            af_label = (
                "PREDIKSI"
                if snap.target_mode == "coasting"
                else ("MENCARI" if snap.target_mode == "searching" else f"AUTO FOKUS {int(snap.target_state[3] * 100)}%")
            )
            canvas.create_rectangle(tx - 58, ty - hh - 22, tx + 58, ty - hh - 4, fill=bg, outline=af_color, width=1)
            canvas.create_text(tx, ty - hh - 13, text=af_label, fill=fg, font=("Segoe UI", 8, "bold"))

        # Top-center compact telemetry pill.
        pill_text = (
            f"SCAN {snap.scan_inliers} titik · {snap.scan_dir} · "
            f"Yaw {snap.cam_rot[0]:+.0f}° · Pitch {snap.cam_rot[1]:+.0f}° · "
            f"Miring {snap.cam_rot[2]:+.0f}° · Maju {snap.scan_div * 100:+.1f}%"
        )
        pill_w = min(w - 24, max(360, len(pill_text) * 6.8 + 24))
        canvas.create_rectangle(cx - pill_w * 0.5, 14, cx + pill_w * 0.5, 38, fill=bg, outline=accent, width=1)
        canvas.create_text(cx, 26, text=pill_text, fill=fg, font=("Consolas", 9, "bold"))

    def close(self) -> None:
        if self._win is not None:
            try:
                self._win.destroy()
            except Exception:
                pass
            self._win = None
            self._canvas = None
            self._hwnd = 0
            self._visible = False
