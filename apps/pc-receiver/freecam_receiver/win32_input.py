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
    "ESC": 0x01,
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
            self._user32.MapVirtualKeyW.argtypes = [ctypes.c_uint, ctypes.c_uint]
            self._user32.MapVirtualKeyW.restype = ctypes.c_uint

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
            scan = int(self._user32.MapVirtualKeyW(vk, 0)) if self._user32 is not None else 0
            evt = _INPUT(type=INPUT_KEYBOARD)
            evt.ki = _KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=0)
            self._send(evt)

        _vk(VK_LWIN, KEYEVENTF_EXTENDEDKEY)
        time.sleep(0.02)
        _vk(VK_LMENU, 0)
        time.sleep(0.02)
        _vk(VK_R, 0)
        time.sleep(0.08)
        _vk(VK_R, KEYEVENTF_KEYUP)
        time.sleep(0.02)
        _vk(VK_LMENU, KEYEVENTF_KEYUP)
        time.sleep(0.02)
        _vk(VK_LWIN, KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP)

    def release_all(self) -> None:
        for key in list(self._held_keys):
            self.key_up(key)
        if self._rmb_held:
            self.mouse_right_up()


# macOS virtual keycodes (Carbon HIToolbox kVK_ANSI_*)
MAC_KEYCODES: dict[str, int] = {
    "W": 13,
    "A": 0,
    "S": 1,
    "D": 2,
    "Q": 12,
    "E": 14,
    "Z": 6,
    "C": 8,
    "R": 15,
    "X": 7,
    "P": 35,
    "L": 37,
    "LSHIFT": 56,
    "ESC": 53,
}

# X11 keysyms for xdotool
LINUX_X11_KEYSYMS: dict[str, str] = {
    "W": "w",
    "A": "a",
    "S": "s",
    "D": "d",
    "Q": "q",
    "E": "e",
    "Z": "z",
    "C": "c",
    "R": "r",
    "X": "x",
    "P": "p",
    "L": "l",
    "LSHIFT": "Shift_L",
    "ESC": "Escape",
}

# Linux evdev keycodes for ydotool
LINUX_EVDEV_CODES: dict[str, int] = {
    "W": 17,
    "A": 30,
    "S": 31,
    "D": 32,
    "Q": 16,
    "E": 18,
    "Z": 44,
    "C": 46,
    "R": 19,
    "X": 45,
    "P": 25,
    "L": 38,
    "LSHIFT": 42,
    "ESC": 1,
}


class MacOSQuartzInputDriver:
    """Native macOS CoreGraphics CGEvent input driver (zero third-party deps)."""

    def __init__(self) -> None:
        self._held_keys: set[str] = set()
        self._rmb_held = False
        self._cg = None
        self._cf = None
        if sys.platform == "darwin":
            try:
                cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
                cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")

                class _CGPoint(ctypes.Structure):
                    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]

                self._CGPoint = _CGPoint
                cg.CGEventCreate.argtypes = [ctypes.c_void_p]
                cg.CGEventCreate.restype = ctypes.c_void_p
                cg.CGEventGetLocation.argtypes = [ctypes.c_void_p]
                cg.CGEventGetLocation.restype = _CGPoint
                cg.CGEventCreateKeyboardEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_bool]
                cg.CGEventCreateKeyboardEvent.restype = ctypes.c_void_p
                cg.CGEventCreateMouseEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint32, _CGPoint, ctypes.c_uint32]
                cg.CGEventCreateMouseEvent.restype = ctypes.c_void_p
                cg.CGEventCreateScrollWheelEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_int32]
                cg.CGEventCreateScrollWheelEvent.restype = ctypes.c_void_p
                cg.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
                cg.CGEventPost.restype = None
                cg.CGEventSetIntegerValueField.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int64]
                cg.CGEventSetIntegerValueField.restype = None
                cg.CGEventSetFlags.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
                cg.CGEventSetFlags.restype = None
                cf.CFRelease.argtypes = [ctypes.c_void_p]
                cf.CFRelease.restype = None

                self._cg = cg
                self._cf = cf
            except OSError:
                self._cg = None
                self._cf = None

    def _current_mouse_point(self):
        evt = self._cg.CGEventCreate(None)
        if not evt:
            return self._CGPoint(0.0, 0.0)
        try:
            return self._cg.CGEventGetLocation(evt)
        finally:
            self._cf.CFRelease(evt)

    def _post_and_release(self, evt) -> None:
        if not evt:
            return
        try:
            self._cg.CGEventPost(0, evt)  # kCGHIDEventTap
        finally:
            self._cf.CFRelease(evt)

    def key_down(self, key: str) -> None:
        code = MAC_KEYCODES.get(key)
        if code is None or key in self._held_keys:
            return
        if self._cg is not None:
            evt = self._cg.CGEventCreateKeyboardEvent(None, code, True)
            if "LSHIFT" in self._held_keys and key != "LSHIFT":
                self._cg.CGEventSetFlags(evt, 0x00020000)  # kCGEventFlagMaskShift
            self._post_and_release(evt)
        self._held_keys.add(key)

    def key_up(self, key: str) -> None:
        code = MAC_KEYCODES.get(key)
        if code is None or key not in self._held_keys:
            return
        if self._cg is not None:
            evt = self._cg.CGEventCreateKeyboardEvent(None, code, False)
            self._post_and_release(evt)
        self._held_keys.discard(key)

    def mouse_move_relative(self, dx: int, dy: int) -> None:
        if dx == 0 and dy == 0:
            return
        if self._cg is None:
            return
        pos = self._current_mouse_point()
        target = self._CGPoint(pos.x + dx, pos.y + dy)
        # kCGEventRightMouseDragged = 6, kCGEventMouseMoved = 5
        ev_type = 6 if self._rmb_held else 5
        btn = 1 if self._rmb_held else 0
        evt = self._cg.CGEventCreateMouseEvent(None, ev_type, target, btn)
        if evt:
            self._cg.CGEventSetIntegerValueField(evt, 4, int(dx))  # kCGMouseEventDeltaX
            self._cg.CGEventSetIntegerValueField(evt, 5, int(dy))  # kCGMouseEventDeltaY
            self._post_and_release(evt)

    def mouse_right_down(self) -> None:
        if self._rmb_held:
            return
        if self._cg is not None:
            pos = self._current_mouse_point()
            evt = self._cg.CGEventCreateMouseEvent(None, 3, pos, 1)  # kCGEventRightMouseDown
            self._post_and_release(evt)
        self._rmb_held = True

    def mouse_right_up(self) -> None:
        if not self._rmb_held:
            return
        if self._cg is not None:
            pos = self._current_mouse_point()
            evt = self._cg.CGEventCreateMouseEvent(None, 4, pos, 1)  # kCGEventRightMouseUp
            self._post_and_release(evt)
        self._rmb_held = False

    def mouse_wheel(self, steps: int) -> None:
        if steps == 0 or self._cg is None:
            return
        evt = self._cg.CGEventCreateScrollWheelEvent(None, 1, 1, int(steps * 3))  # line units
        self._post_and_release(evt)

    def send_win_alt_r(self) -> None:
        """Open macOS Screenshot/Recording overlay (Cmd + Shift + 5)."""
        if self._cg is None:
            return
        flags = 0x00100000 | 0x00020000  # Command | Shift
        down = self._cg.CGEventCreateKeyboardEvent(None, 23, True)
        if down:
            self._cg.CGEventSetFlags(down, flags)
            self._post_and_release(down)
        up = self._cg.CGEventCreateKeyboardEvent(None, 23, False)
        if up:
            self._cg.CGEventSetFlags(up, flags)
            self._post_and_release(up)

    def release_all(self) -> None:
        for key in list(self._held_keys):
            self.key_up(key)
        if self._rmb_held:
            self.mouse_right_up()


class LinuxInputDriver:
    """Linux input driver supporting xdotool (X11) and ydotool (Wayland)."""

    def __init__(self) -> None:
        import shutil

        self._held_keys: set[str] = set()
        self._rmb_held = False
        self._backend = ""
        if sys.platform.startswith("linux"):
            if shutil.which("xdotool"):
                self._backend = "xdotool"
            elif shutil.which("ydotool"):
                self._backend = "ydotool"

    @property
    def backend(self) -> str:
        return self._backend

    def _run(self, args: list[str]) -> None:
        if not self._backend:
            return
        import subprocess

        try:
            subprocess.Popen(
                args,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            pass

    def key_down(self, key: str) -> None:
        if key in self._held_keys:
            return
        if self._backend == "xdotool":
            sym = LINUX_X11_KEYSYMS.get(key)
            if sym:
                self._run(["xdotool", "keydown", sym])
        elif self._backend == "ydotool":
            code = LINUX_EVDEV_CODES.get(key)
            if code is not None:
                self._run(["ydotool", "key", f"{code}:1"])
        self._held_keys.add(key)

    def key_up(self, key: str) -> None:
        if key not in self._held_keys:
            return
        if self._backend == "xdotool":
            sym = LINUX_X11_KEYSYMS.get(key)
            if sym:
                self._run(["xdotool", "keyup", sym])
        elif self._backend == "ydotool":
            code = LINUX_EVDEV_CODES.get(key)
            if code is not None:
                self._run(["ydotool", "key", f"{code}:0"])
        self._held_keys.discard(key)

    def mouse_move_relative(self, dx: int, dy: int) -> None:
        if dx == 0 and dy == 0:
            return
        if self._backend == "xdotool":
            self._run(["xdotool", "mousemove_relative", "--", str(int(dx)), str(int(dy))])
        elif self._backend == "ydotool":
            self._run(["ydotool", "mousemove", "--", str(int(dx)), str(int(dy))])

    def mouse_right_down(self) -> None:
        if self._rmb_held:
            return
        if self._backend == "xdotool":
            self._run(["xdotool", "mousedown", "3"])
        elif self._backend == "ydotool":
            self._run(["ydotool", "click", "0x41"])  # right button down
        self._rmb_held = True

    def mouse_right_up(self) -> None:
        if not self._rmb_held:
            return
        if self._backend == "xdotool":
            self._run(["xdotool", "mouseup", "3"])
        elif self._backend == "ydotool":
            self._run(["ydotool", "click", "0x81"])  # right button up
        self._rmb_held = False

    def mouse_wheel(self, steps: int) -> None:
        if steps == 0:
            return
        count = min(10, abs(int(steps)))
        if self._backend == "xdotool":
            btn = "4" if steps > 0 else "5"
            self._run(["xdotool", "click", "--repeat", str(count), btn])
        elif self._backend == "ydotool":
            dy = int(steps)
            self._run(["ydotool", "mousemove", "-w", "--", "0", str(dy)])

    def send_win_alt_r(self) -> None:
        """No universal recording chord on Linux; use desktop recorder when needed."""
        return

    def release_all(self) -> None:
        for key in list(self._held_keys):
            self.key_up(key)
        if self._rmb_held:
            self.mouse_right_up()


def create_input_driver() -> InputDriver:
    """Return the native input driver for the current operating system."""
    if sys.platform == "win32":
        return Win32SendInputDriver()
    if sys.platform == "darwin":
        return MacOSQuartzInputDriver()
    if sys.platform.startswith("linux"):
        return LinuxInputDriver()
    return Win32SendInputDriver()
