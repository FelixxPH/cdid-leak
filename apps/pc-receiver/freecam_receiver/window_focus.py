"""Foreground window detection strictly isolated to Roblox client processes."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass

ROBLOX_PROCESS_NAMES = frozenset({"robloxplayerbeta.exe", "robloxstudiobeta.exe"})
UWP_HOST_NAMES = frozenset({"windows10universal.exe", "applicationframehost.exe"})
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


def find_roblox_hwnd() -> int:
    """Return the first visible top-level Roblox window HWND, or 0 if not running."""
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


def focus_roblox_window() -> bool:
    """Restore and bring Roblox to the foreground when Start Cine is pressed."""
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


class WindowFocusChecker:
    def __init__(self) -> None:
        self._is_windows = sys.platform == "win32"
        self._own_pid = os.getpid()
        self._user32 = None
        self._kernel32 = None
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

    def check(self) -> FocusInfo:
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
