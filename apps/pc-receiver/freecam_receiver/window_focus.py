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

        process_name = ""
        if pid.value:
            handle = self._kernel32.OpenProcess(
                PROCESS_QUERY_LIMITED_INFORMATION,
                False,
                pid.value,
            )
            if handle:
                try:
                    size = wintypes.DWORD(512)
                    path_buf = ctypes.create_unicode_buffer(size.value)
                    if self._kernel32.QueryFullProcessImageNameW(
                        handle,
                        0,
                        path_buf,
                        ctypes.byref(size),
                    ):
                        process_name = os.path.basename(path_buf.value)
                finally:
                    self._kernel32.CloseHandle(handle)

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
