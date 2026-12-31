"""Self-update checker and SHA-256 verified downloader for CDID Freecam Studio."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

SITE_ORIGIN = "https://cdid-leak.pages.dev"
MANIFEST_URL = f"{SITE_ORIGIN}/downloads/release.json"
DOWNLOAD_CHUNK = 65536
UPDATE_POLL_INTERVAL_SEC = 5.0


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    url: str
    sha256: str
    size_bytes: int


def parse_version(version: str) -> tuple[int, ...]:
    nums = [int(n) for n in re.findall(r"\d+", version or "")]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums[:4])


def is_newer(remote: str, local: str) -> bool:
    return parse_version(remote) > parse_version(local)


def _resolve_url(raw_url: str, manifest_url: str) -> str:
    if raw_url.startswith(("http://", "https://")):
        return raw_url
    if raw_url.startswith("/"):
        return f"{SITE_ORIGIN}{raw_url}"
    base = manifest_url.rsplit("/", 1)[0]
    return f"{base}/{raw_url}"


def current_platform_key() -> str:
    if sys.platform == "darwin":
        return "macos"
    if sys.platform.startswith("linux"):
        return "linux"
    return "windows"


def check_for_update(
    current_version: str,
    manifest_url: str = MANIFEST_URL,
    timeout: float = 5.0,
) -> UpdateInfo | None:
    """Fetch release.json and return UpdateInfo if a newer package for this OS is available."""
    sep = "&" if "?" in manifest_url else "?"
    fetch_url = f"{manifest_url}{sep}t={int(time.time())}"
    req = urllib.request.Request(
        fetch_url,
        headers={
            "User-Agent": f"CDID-Freecam-Studio/{current_version}",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None

    if not isinstance(data, dict):
        return None
    remote_version = str(data.get("version") or "").strip()
    if not remote_version or not is_newer(remote_version, current_version):
        return None

    plat_key = current_platform_key()
    platforms = data.get("platforms")
    entry = None
    if isinstance(platforms, dict) and isinstance(platforms.get(plat_key), dict):
        entry = platforms.get(plat_key)
    elif plat_key == "windows" and isinstance(data.get("pc"), dict):
        entry = data.get("pc")

    if not isinstance(entry, dict) or not entry.get("available"):
        return None

    raw_url = str(entry.get("url") or "").strip()
    if not raw_url:
        return None

    return UpdateInfo(
        version=remote_version,
        url=_resolve_url(raw_url, manifest_url),
        sha256=str(entry.get("sha256") or "").strip().lower(),
        size_bytes=int(entry.get("sizeBytes") or 0),
    )


def download_update(
    info: UpdateInfo,
    dest_dir: Path | None = None,
    on_progress: Callable[[int, int], None] | None = None,
    timeout: float = 30.0,
) -> Path:
    """Stream installer binary to disk and verify SHA-256 checksum when provided."""
    target_dir = dest_dir if dest_dir is not None else Path(tempfile.gettempdir()) / "cdid-freecam-update"
    target_dir.mkdir(parents=True, exist_ok=True)
    clean_path = info.url.split("?", 1)[0].lower()
    if clean_path.endswith(".tar.gz"):
        ext = ".tar.gz"
    elif clean_path.endswith(".zip"):
        ext = ".zip"
    else:
        ext = ".exe"
    dest = target_dir / f"cdid-freecam-setup-{info.version}{ext}"
    tmp = dest.with_name(dest.name + ".part")

    req = urllib.request.Request(
        info.url,
        headers={
            "User-Agent": "CDID-Freecam-Studio-Updater",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
        },
    )
    hasher = hashlib.sha256()
    received = 0

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        total = int(resp.headers.get("Content-Length") or info.size_bytes or 0)
        with tmp.open("wb") as out:
            while True:
                chunk = resp.read(DOWNLOAD_CHUNK)
                if not chunk:
                    break
                out.write(chunk)
                hasher.update(chunk)
                received += len(chunk)
                if on_progress is not None:
                    on_progress(received, total)

    digest = hasher.hexdigest().lower()
    if info.sha256 and digest != info.sha256:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise ValueError(f"Checksum mismatch: expected {info.sha256[:12]}, got {digest[:12]}")

    tmp.replace(dest)
    return dest


def launch_installer_update(
    installer_path: Path,
    source_installer: Path | None = None,
) -> None:
    """Spawn downloaded installer in --update mode detached from current process."""
    flags = 0
    if sys.platform == "win32":
        flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    cmd = [str(installer_path), "--update", "--wait-pid", str(os.getpid())]
    if source_installer is not None:
        cmd.extend(["--source-installer", str(source_installer)])
    subprocess.Popen(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=flags,
        close_fds=True,
    )


class UpdatePoller:
    """Periodically checks for newer app releases in a background daemon thread."""

    def __init__(
        self,
        current_version: str,
        on_update: Callable[[UpdateInfo], None],
        interval_sec: float = UPDATE_POLL_INTERVAL_SEC,
        checker: Callable[..., UpdateInfo | None] = check_for_update,
    ) -> None:
        self._current_version = current_version
        self._on_update = on_update
        self._interval_sec = max(0.05, float(interval_sec))
        self._checker = checker
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_notified_version = ""

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, name="fc-upd-poll", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=1.5)
            self._thread = None

    def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                info = self._checker(self._current_version, timeout=4.0)
            except Exception:
                info = None
            if info is not None and info.version != self._last_notified_version:
                self._last_notified_version = info.version
                try:
                    self._on_update(info)
                except Exception:
                    pass
            self._stop_event.wait(self._interval_sec)
