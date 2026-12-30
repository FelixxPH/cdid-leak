"""Automatic Windows Firewall permission helper and optional LocalAppData installer."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

RULE_NAME = "CDID Freecam UDP v3"
MEDIA_RULE_NAME = "CDID Freecam Web v3"
CREATE_NO_WINDOW = 0x08000000
DETACHED_PROCESS = 0x00000008


def _rule_exists(name: str) -> bool:
    try:
        proc = subprocess.run(
            ["netsh", "advfirewall", "firewall", "show", "rule", f"name={name}"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
            timeout=5,
            check=False,
        )
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _firewall_add_cmd() -> str:
    return (
        f'/c netsh advfirewall firewall add rule name="{RULE_NAME}" '
        "dir=in action=allow protocol=UDP localport=5005,5006 profile=any remoteip=localsubnet "
        f'&& netsh advfirewall firewall add rule name="{MEDIA_RULE_NAME}" '
        "dir=in action=allow protocol=TCP localport=5007,5443 profile=any remoteip=localsubnet"
    )


def has_firewall_rule() -> bool:
    if sys.platform != "win32":
        return True
    return _rule_exists(RULE_NAME) and _rule_exists(MEDIA_RULE_NAME)


def request_firewall_permission() -> bool:
    """Launch detached PowerShell UAC prompt so Tkinter's Win32 message queue never stalls."""
    if sys.platform != "win32":
        return True
    if has_firewall_rule():
        return True

    cmd_args = _firewall_add_cmd().replace("'", "''")
    ps_cmd = (
        "Start-Process -FilePath 'cmd.exe' -Verb RunAs -WindowStyle Hidden -Wait "
        f"-ArgumentList '{cmd_args}'"
    )
    proc = None
    try:
        proc = subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_cmd],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW | DETACHED_PROCESS,
        )
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        if proc is not None:
            proc.kill()
    except OSError:
        return False

    return has_firewall_rule()


def install_to_local_appdata() -> Path | None:
    """Copy the frozen receiver binary to LocalAppData and create a Start Menu shortcut."""
    if sys.platform != "win32" or not (getattr(sys, "frozen", False) or "__compiled__" in globals()):
        return None

    local_app = os.environ.get("LOCALAPPDATA")
    app_data = os.environ.get("APPDATA")
    if not local_app:
        return None

    install_dir = Path(local_app) / "CDIDFreecam"
    install_dir.mkdir(parents=True, exist_ok=True)
    target = install_dir / "cdid-freecam-pc.exe"
    src = Path(sys.executable).resolve()
    candidates: list[Path] = []
    onefile = os.environ.get("NUITKA_ONEFILE_BINARY")
    if onefile:
        candidates.append(Path(onefile))
    if sys.argv and sys.argv[0] and Path(sys.argv[0]).suffix.lower() == ".exe":
        candidates.append(Path(sys.argv[0]))
    candidates.append(Path(sys.executable))
    for cand in candidates:
        try:
            resolved = cand.resolve()
            if resolved.is_file():
                src = resolved
                break
        except OSError:
            continue
    if src.resolve() != target.resolve():
        shutil.copy2(src, target)

    if app_data:
        shortcut = Path(app_data) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "CDID Freecam.lnk"
        ps_cmd = (
            f'$ws = New-Object -ComObject WScript.Shell; '
            f'$sc = $ws.CreateShortcut("{shortcut}"); '
            f'$sc.TargetPath = "{target}"; '
            f'$sc.WorkingDirectory = "{install_dir}"; '
            f'$sc.Save()'
        )
        subprocess.run(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_cmd],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
            timeout=10,
            check=False,
        )

    request_firewall_permission()
    return target


def check_macos_accessibility() -> bool:
    """Return True when macOS Accessibility permission is granted for input injection."""
    if sys.platform != "darwin":
        return True
    try:
        import ctypes

        app_svc = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
        app_svc.AXIsProcessTrusted.restype = ctypes.c_bool
        return bool(app_svc.AXIsProcessTrusted())
    except OSError:
        return False


def open_macos_accessibility_settings() -> bool:
    if sys.platform != "darwin":
        return False
    try:
        subprocess.Popen(
            ["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except OSError:
        return False


def get_platform_permission_info() -> tuple[str, bool, str]:
    """Return (label, is_ready, action_label) for the active OS."""
    if sys.platform == "win32":
        return ("Firewall LAN", has_firewall_rule(), "Izinkan")
    if sys.platform == "darwin":
        return ("Aksesibilitas", check_macos_accessibility(), "Buka Pengaturan")
    if shutil.which("xdotool"):
        return ("Input (xdotool)", True, "")
    if shutil.which("ydotool"):
        return ("Input (ydotool)", True, "")
    return ("Input (xdotool)", False, "")
