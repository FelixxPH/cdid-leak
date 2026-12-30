"""Win32 SendInput driver using hardware scan codes for 3D camera control."""

from __future__ import annotations

import ctypes
import sys
from typing import Protocol

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008

VK_LWIN = 0x5B
VK_LMENU = 0xA4
VK_R = 0x52

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_WHEEL = 0x0800
WHEEL_DELTA = 120

# Set 1 hardware scan codes so DirectInput/Roblox registers key holds reliably.
SCAN_CODES: dict[str, int] = {
    "W": 0x11,
    "A": 0x1E,
    "S": 0x1F,
    "D": 0x20,
    "Q": 0x10,
    "E": 0x12,
    "Z": 0x2C,
    "C": 0x2E,
    "R": 0x13,
    "X": 0x2D,
    "P": 0x19,
    "L": 0x26,
    "LSHIFT": 0x2A,
}


class InputDriver(Protocol):
    def key_down(self, key: str) -> None: ...
    def key_up(self, key: str) -> None: ...
    def mouse_move_relative(self, dx: int, dy: int) -> None: ...
    def mouse_right_down(self) -> None: ...
    def mouse_right_up(self) -> None: ...
    def mouse_wheel(self, steps: int) -> None: ...
    def send_win_alt_r(self) -> None: ...
    def release_all(self) -> None: ...


# ULONG_PTR matches pointer width (64-bit on x64 Windows) for correct SendInput union size.
ULONG_PTR = ctypes.c_size_t


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", ctypes.c_ulong),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.c_ushort),
        ("wScan", ctypes.c_ushort),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", ctypes.c_ulong),
        ("wParamL", ctypes.c_ushort),
        ("wParamH", ctypes.c_ushort),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", _MOUSEINPUT),
        ("ki", _KEYBDINPUT),
        ("hi", _HARDWAREINPUT),
    ]


class _INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [
        ("type", ctypes.c_ulong),
        ("u", _INPUT_UNION),
    ]


class Win32SendInputDriver:
    def __init__(self) -> None:
        self._held_keys: set[str] = set()
        self._rmb_held = False
        self._user32 = None
        if sys.platform == "win32":
            self._user32 = ctypes.WinDLL("user32", use_last_error=True)
            self._user32.SendInput.argtypes = [
                ctypes.c_uint,
                ctypes.POINTER(_INPUT),
                ctypes.c_int,
            ]
            self._user32.SendInput.restype = ctypes.c_uint

    def _send(self, event: _INPUT) -> None:
        if self._user32 is None:
            return
        arr = (_INPUT * 1)(event)
        self._user32.SendInput(1, arr, ctypes.sizeof(_INPUT))

    def key_down(self, key: str) -> None:
        scan = SCAN_CODES.get(key)
        if scan is None or key in self._held_keys:
            return
        evt = _INPUT(type=INPUT_KEYBOARD)
        evt.ki = _KEYBDINPUT(wVk=0, wScan=scan, dwFlags=KEYEVENTF_SCANCODE, time=0, dwExtraInfo=0)
        self._send(evt)
        self._held_keys.add(key)

    def key_up(self, key: str) -> None:
        scan = SCAN_CODES.get(key)
        if scan is None or key not in self._held_keys:
            return
        evt = _INPUT(type=INPUT_KEYBOARD)
        evt.ki = _KEYBDINPUT(
            wVk=0,
            wScan=scan,
            dwFlags=KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP,
            time=0,
            dwExtraInfo=0,
        )
        self._send(evt)
        self._held_keys.discard(key)

    def mouse_move_relative(self, dx: int, dy: int) -> None:
        if dx == 0 and dy == 0:
            return
        evt = _INPUT(type=INPUT_MOUSE)
        evt.mi = _MOUSEINPUT(dx=dx, dy=dy, mouseData=0, dwFlags=MOUSEEVENTF_MOVE, time=0, dwExtraInfo=0)
        self._send(evt)

    def mouse_right_down(self) -> None:
        if self._rmb_held:
            return
        evt = _INPUT(type=INPUT_MOUSE)
        evt.mi = _MOUSEINPUT(
            dx=0,
            dy=0,
            mouseData=0,
            dwFlags=MOUSEEVENTF_RIGHTDOWN,
            time=0,
            dwExtraInfo=0,
        )
        self._send(evt)
        self._rmb_held = True

    def mouse_right_up(self) -> None:
        if not self._rmb_held:
            return
        evt = _INPUT(type=INPUT_MOUSE)
        evt.mi = _MOUSEINPUT(
            dx=0,
            dy=0,
            mouseData=0,
            dwFlags=MOUSEEVENTF_RIGHTUP,
            time=0,
            dwExtraInfo=0,
        )
        self._send(evt)
        self._rmb_held = False

    def mouse_wheel(self, steps: int) -> None:
        if steps == 0:
            return
        raw_delta = int(steps * WHEEL_DELTA) & 0xFFFFFFFF
        evt = _INPUT(type=INPUT_MOUSE)
        evt.mi = _MOUSEINPUT(
            dx=0,
            dy=0,
            mouseData=raw_delta,
            dwFlags=MOUSEEVENTF_WHEEL,
            time=0,
            dwExtraInfo=0,
        )
        self._send(evt)

    def send_win_alt_r(self) -> None:
        """Trigger Windows Xbox Game Bar start/stop recording chord (Win + Alt + R)."""
        import time

        def _vk(vk: int, flags: int = 0) -> None:
            evt = _INPUT(type=INPUT_KEYBOARD)
            evt.ki = _KEYBDINPUT(wVk=vk, wScan=0, dwFlags=flags, time=0, dwExtraInfo=0)
            self._send(evt)

        _vk(VK_LWIN, KEYEVENTF_EXTENDEDKEY)
        _vk(VK_LMENU, 0)
        _vk(VK_R, 0)
        time.sleep(0.04)
        _vk(VK_R, KEYEVENTF_KEYUP)
        _vk(VK_LMENU, KEYEVENTF_KEYUP)
        _vk(VK_LWIN, KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP)

    def release_all(self) -> None:
        for key in list(self._held_keys):
            self.key_up(key)
        if self._rmb_held:
            self.mouse_right_up()
