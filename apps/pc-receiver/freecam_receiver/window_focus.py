"""Foreground window detection strictly isolated to Roblox client processes."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass

ROBLOX_PROCESS_NAMES = frozenset(
    {
        "robloxplayerbeta.exe",
        "robloxstudiobeta.exe",
        "robloxplayer",
        "robloxstudio",
        "roblox",
        "sober",
        "org.vinegarhq.sober",
        "vinegar",
    }
)
UWP_HOST_NAMES = frozenset({"windows10universal.exe", "applicationframehost.exe"})
WINE_HOST_NAMES = frozenset({"wine64-preloader", "wine-preloader"})
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


@dataclass(frozen=True)
class FocusInfo:
    is_roblox: bool
    title: str
    process_name: str


def is_roblox_window(title: str, process_name: str) -> bool:
    """Match Roblox executables directly so browser tabs mentioning Roblox are ignored."""
    proc = process_name.strip().lower()
    clean_title = title.strip().lower()
    if proc in ROBLOX_PROCESS_NAMES:
        return True
    if proc in UWP_HOST_NAMES and "roblox" in clean_title:
        return True
    if proc in WINE_HOST_NAMES and "roblox" in clean_title:
        return True
    if not proc and clean_title == "roblox":
        return True
    return False


def _get_process_name_for_pid(kernel32, ctypes, wintypes, pid: int) -> str:
    if not pid:
        return ""
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(512)
        path_buf = ctypes.create_unicode_buffer(size.value)
        if kernel32.QueryFullProcessImageNameW(handle, 0, path_buf, ctypes.byref(size)):
            return os.path.basename(path_buf.value)
        return ""
    finally:
        kernel32.CloseHandle(handle)


def _pgrep_first_pid(pattern: str) -> int:
    try:
        proc = subprocess.run(
            ["pgrep", "-fi", pattern],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if proc.returncode == 0:
            for line in proc.stdout.splitlines():
                line = line.strip()
                if line.isdigit():
                    return int(line)
    except (OSError, subprocess.SubprocessError):
        pass
    return 0


def find_roblox_hwnd() -> int:
    """Return the first visible Roblox window handle (Windows) or PID (macOS/Linux), or 0."""
    if sys.platform == "darwin":
        return _pgrep_first_pid(r"RobloxPlayer|RobloxStudio|/Roblox\.app")
    if sys.platform.startswith("linux"):
        return _pgrep_first_pid(r"sober|RobloxPlayerBeta|RobloxStudio")
    if sys.platform != "win32":
        return 0
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    own_pid = os.getpid()
    found = [0]
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _enum_cb(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == 0 or pid.value == own_pid:
            return True
        proc = _get_process_name_for_pid(kernel32, ctypes, wintypes, pid.value)
        if proc.strip().lower() in ROBLOX_PROCESS_NAMES:
            found[0] = int(hwnd)
            return False
        if proc.strip().lower() in UWP_HOST_NAMES:
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                if is_roblox_window(buf.value, proc):
                    found[0] = int(hwnd)
                    return False
        return True

    user32.EnumWindows(WNDENUMPROC(_enum_cb), 0)
    return found[0]


def is_roblox_running() -> bool:
    return find_roblox_hwnd() != 0


def get_roblox_window_rect() -> tuple[int, int, int, int] | None:
    """Return (x, y, width, height) of the visible Roblox client viewport (excluding titlebar/borders)."""
    if sys.platform != "win32":
        return None
    hwnd = find_roblox_hwnd()
    if not hwnd:
        return None
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    if user32.IsIconic(hwnd) or not user32.IsWindowVisible(hwnd):
        return None

    client_rect = wintypes.RECT()
    origin = wintypes.POINT(0, 0)
    if (
        user32.GetClientRect(hwnd, ctypes.byref(client_rect))
        and user32.ClientToScreen(hwnd, ctypes.byref(origin))
        and client_rect.right >= 64
        and client_rect.bottom >= 48
    ):
        return (int(origin.x), int(origin.y), int(client_rect.right), int(client_rect.bottom))

    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    w = rect.right - rect.left
    h = rect.bottom - rect.top
    if w < 64 or h < 48:
        return None
    return (int(rect.left), int(rect.top), int(w), int(h))


def focus_roblox_window() -> bool:
    """Restore and bring Roblox to the foreground when Start Cine is pressed."""
    if sys.platform == "darwin":
        try:
            proc = subprocess.run(
                ["osascript", "-e", 'tell application "Roblox" to activate'],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=3,
                check=False,
            )
            return proc.returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False
    if sys.platform.startswith("linux"):
        if shutil.which("xdotool"):
            try:
                proc = subprocess.run(
                    ["xdotool", "search", "--name", "Roblox", "windowactivate"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=3,
                    check=False,
                )
                return proc.returncode == 0
            except (OSError, subprocess.SubprocessError):
                return False
        return is_roblox_running()
    if sys.platform != "win32":
        return False
    hwnd = find_roblox_hwnd()
    if not hwnd:
        return False
    import ctypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    user32.SetForegroundWindow(hwnd)
    return True


def set_roblox_topmost(enabled: bool) -> bool:
    """Keep the Roblox window above other windows while Cine mode is active (Windows)."""
    if sys.platform != "win32":
        return False
    hwnd = find_roblox_hwnd()
    if not hwnd:
        return False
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
    HWND_TOPMOST = wintypes.HWND(-1)
    HWND_NOTOPMOST = wintypes.HWND(-2)
    SWP_NOMOVE = 0x0002
    SWP_NOSIZE = 0x0001
    SWP_NOACTIVATE = 0x0010
    insert_after = HWND_TOPMOST if enabled else HWND_NOTOPMOST
    return bool(user32.SetWindowPos(hwnd, insert_after, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE))


def center_cursor_in_roblox() -> bool:
    """Move the cursor to the center of the foreground Roblox client area before holding RMB."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return False
    rect = wintypes.RECT()
    origin = wintypes.POINT(0, 0)
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        return False
    if rect.right < 10 or rect.bottom < 10:
        return False
    if not user32.ClientToScreen(hwnd, ctypes.byref(origin)):
        return False
    return bool(user32.SetCursorPos(origin.x + rect.right // 2, origin.y + rect.bottom // 2))


class WindowFocusChecker:
    def __init__(self) -> None:
        self._is_windows = sys.platform == "win32"
        self._is_macos = sys.platform == "darwin"
        self._is_linux = sys.platform.startswith("linux")
        self._has_xdotool = bool(shutil.which("xdotool")) if self._is_linux else False
        self._own_pid = os.getpid()
        self._user32 = None
        self._kernel32 = None
        self._cached_at = 0.0
        self._cached_focus = FocusInfo(is_roblox=False, title="", process_name="")
        if self._is_windows:
            import ctypes
            from ctypes import wintypes

            self._ctypes = ctypes
            self._wintypes = wintypes
            self._user32 = ctypes.WinDLL("user32", use_last_error=True)
            self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

            self._user32.GetForegroundWindow.restype = wintypes.HWND
            self._user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
            self._user32.GetWindowTextLengthW.restype = ctypes.c_int
            self._user32.GetWindowTextW.argtypes = [
                wintypes.HWND,
                wintypes.LPWSTR,
                ctypes.c_int,
            ]
            self._user32.GetWindowTextW.restype = ctypes.c_int
            self._user32.GetWindowThreadProcessId.argtypes = [
                wintypes.HWND,
                ctypes.POINTER(wintypes.DWORD),
            ]
            self._user32.GetWindowThreadProcessId.restype = wintypes.DWORD

            self._kernel32.OpenProcess.argtypes = [
                wintypes.DWORD,
                wintypes.BOOL,
                wintypes.DWORD,
            ]
            self._kernel32.OpenProcess.restype = wintypes.HANDLE
            self._kernel32.QueryFullProcessImageNameW.argtypes = [
                wintypes.HANDLE,
                wintypes.DWORD,
                wintypes.LPWSTR,
                ctypes.POINTER(wintypes.DWORD),
            ]
            self._kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
            self._kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
            self._kernel32.CloseHandle.restype = wintypes.BOOL

    def _check_macos(self) -> FocusInfo:
        now = time.monotonic()
        if (now - self._cached_at) < 0.35:
            return self._cached_focus
        self._cached_at = now
        try:
            proc = subprocess.run(
                [
                    "osascript",
                    "-e",
                    'tell application "System Events" to get name of first application process whose frontmost is true',
                ],
                capture_output=True,
                text=True,
                timeout=2,
                check=False,
            )
            name = proc.stdout.strip() if proc.returncode == 0 else ""
            info = FocusInfo(
                is_roblox=is_roblox_window(name, name),
                title=name,
                process_name=name,
            )
        except (OSError, subprocess.SubprocessError):
            info = FocusInfo(is_roblox=False, title="", process_name="")
        self._cached_focus = info
        return info

    def _check_linux(self) -> FocusInfo:
        now = time.monotonic()
        if (now - self._cached_at) < 0.35:
            return self._cached_focus
        self._cached_at = now
        if self._has_xdotool:
            try:
                pid_proc = subprocess.run(
                    ["xdotool", "getactivewindow", "getwindowpid"],
                    capture_output=True,
                    text=True,
                    timeout=1.5,
                    check=False,
                )
                title_proc = subprocess.run(
                    ["xdotool", "getactivewindow", "getwindowname"],
                    capture_output=True,
                    text=True,
                    timeout=1.5,
                    check=False,
                )
                pid_str = pid_proc.stdout.strip() if pid_proc.returncode == 0 else ""
                title = title_proc.stdout.strip() if title_proc.returncode == 0 else ""
                proc_name = ""
                if pid_str.isdigit():
                    comm_path = f"/proc/{pid_str}/comm"
                    try:
                        proc_name = open(comm_path, encoding="utf-8", errors="ignore").read().strip()
                    except OSError:
                        proc_name = ""
                info = FocusInfo(
                    is_roblox=is_roblox_window(title, proc_name),
                    title=title,
                    process_name=proc_name,
                )
                self._cached_focus = info
                return info
            except (OSError, subprocess.SubprocessError):
                pass
        # Wayland fallback without xdotool: allow input when Roblox/Sober process is running.
        running = is_roblox_running()
        info = FocusInfo(
            is_roblox=running,
            title="Roblox" if running else "",
            process_name="sober" if running else "",
        )
        self._cached_focus = info
        return info

    def check(self) -> FocusInfo:
        if self._is_macos:
            return self._check_macos()
        if self._is_linux:
            return self._check_linux()
        if not self._is_windows or self._user32 is None or self._kernel32 is None:
            return FocusInfo(is_roblox=False, title="", process_name="")

        ctypes = self._ctypes
        wintypes = self._wintypes

        hwnd = self._user32.GetForegroundWindow()
        if not hwnd:
            return FocusInfo(is_roblox=False, title="", process_name="")

        # Check PID first: calling GetWindowTextW on our own Tk window deadlocks if UI waits on locks.
        pid = wintypes.DWORD(0)
        self._user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == self._own_pid:
            return FocusInfo(is_roblox=False, title="CDID Freecam", process_name="cdid-freecam-pc.exe")

        process_name = _get_process_name_for_pid(self._kernel32, ctypes, wintypes, pid.value)

        proc_lower = process_name.strip().lower()
        title = ""
        if proc_lower in UWP_HOST_NAMES or not proc_lower:
            length = self._user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                self._user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value

        return FocusInfo(
            is_roblox=is_roblox_window(title, process_name),
            title=title,
            process_name=process_name,
        )
