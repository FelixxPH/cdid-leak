"""Automatic Windows Firewall permission helper and optional LocalAppData installer."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

RULE_NAME = "CDID Freecam UDP v2"
MEDIA_RULE_NAME = "CDID Freecam Media v2"
CREATE_NO_WINDOW = 0x08000000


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
        "dir=in action=allow protocol=TCP localport=5007 profile=any remoteip=localsubnet"
    )


def has_firewall_rule() -> bool:
    if sys.platform != "win32":
        return True
    return _rule_exists(RULE_NAME) and _rule_exists(MEDIA_RULE_NAME)


def request_firewall_permission() -> bool:
    """Prompt UAC once to add Private UDP 5005,5006 and TCP 5007 inbound rules."""
    if sys.platform != "win32":
        return True
    if has_firewall_rule():
        return True

    import ctypes

    result = ctypes.windll.shell32.ShellExecuteW(
        None,
        "runas",
        "cmd.exe",
        _firewall_add_cmd(),
        None,
        0,
    )
    # ShellExecuteW returns > 32 when the elevated process launch succeeds.
    if result <= 32:
        return False

    for _ in range(12):
        time.sleep(0.25)
        if has_firewall_rule():
            return True
    return has_firewall_rule()


def install_to_local_appdata() -> Path | None:
    """Copy the frozen receiver binary to LocalAppData and create a Start Menu shortcut."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return None

    local_app = os.environ.get("LOCALAPPDATA")
    app_data = os.environ.get("APPDATA")
    if not local_app:
        return None

    install_dir = Path(local_app) / "CDIDFreecam"
    install_dir.mkdir(parents=True, exist_ok=True)
    target = install_dir / "cdid-freecam-pc.exe"
    src = Path(sys.executable)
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
