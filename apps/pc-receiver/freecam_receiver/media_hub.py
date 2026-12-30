"""Local LAN HTTP media server for syncing captured photos and videos to the phone."""

from __future__ import annotations

import os
import secrets
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

MEDIA_PORT = 5007
MAX_ITEMS = 30
CHUNK_SIZE = 65536


@dataclass(frozen=True)
class MediaItem:
    id: str
    kind: str  # "photo" | "video"
    name: str
    path: Path
    size: int

    def to_payload(self, local_ip: str, port: int) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "name": self.name,
            "size": self.size,
            "url": f"http://{local_ip}:{port}/media/{self.id}",
        }


import sys


def default_video_dirs() -> list[Path]:
    if sys.platform == "win32":
        user_profile = Path(os.environ.get("USERPROFILE") or str(Path.home()))
        return [
            user_profile / "Videos" / "Captures",
            user_profile / "Videos",
        ]
    home = Path.home()
    if sys.platform == "darwin":
        return [
            home / "Desktop",
            home / "Movies",
            home / "Movies" / "CDID Freecam",
        ]
    return [
        home / "Videos",
        home / "Videos" / "CDID Freecam",
    ]


class MediaHub:
    def __init__(
        self,
        host: str = "0.0.0.0",
        port: int = MEDIA_PORT,
        video_dirs: list[Path] | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self._video_dirs = video_dirs if video_dirs is not None else default_video_dirs()
        self._lock = threading.RLock()
        self._items: OrderedDict[str, MediaItem] = OrderedDict()
        self._latest: MediaItem | None = None
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._preview_lock = threading.Lock()
        self._preview_cache: tuple[float, bytes, str] | None = None

    def preview_url(self, local_ip: str) -> str:
        return f"http://{local_ip}:{self.port}/frame.jpg"

    def _get_preview_frame(self) -> tuple[bytes, str] | None:
        from .capture import capture_roblox_preview_jpeg

        now = time.monotonic()
        with self._preview_lock:
            if self._preview_cache is not None and (now - self._preview_cache[0]) < 0.025:
                return (self._preview_cache[1], self._preview_cache[2])
        frame = capture_roblox_preview_jpeg(max_width=640, quality=62)
        if frame is not None:
            with self._preview_lock:
                self._preview_cache = (time.monotonic(), frame[0], frame[1])
        return frame

    def start(self) -> None:
        if self._httpd is not None:
            return
        self._stop_event.clear()
        hub = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def do_GET(self) -> None:
                clean_path = self.path.split("?", 1)[0]
                if clean_path == "/frame.jpg":
                    frame = hub._get_preview_frame()
                    if frame is None:
                        self.send_response(204)
                        self.end_headers()
                        return
                    data, mime = frame
                    try:
                        self.send_response(200)
                        self.send_header("Content-Type", mime)
                        self.send_header("Content-Length", str(len(data)))
                        self.send_header("Cache-Control", "no-store")
                        self.end_headers()
                        self.wfile.write(data)
                    except OSError:
                        pass
                    return

                prefix = "/media/"
                if not clean_path.startswith(prefix):
                    self.send_response(404)
                    self.end_headers()
                    return
                media_id = clean_path[len(prefix) :]
                if not media_id.isalnum() or len(media_id) > 32:
                    self.send_response(404)
                    self.end_headers()
                    return
                item = hub.get(media_id)
                if item is None or not item.path.is_file():
                    self.send_response(404)
                    self.end_headers()
                    return
                try:
                    file_size = item.path.stat().st_size
                    mime = "image/png" if item.kind == "photo" else "video/mp4"
                    self.send_response(200)
                    self.send_header("Content-Type", mime)
                    self.send_header("Content-Length", str(file_size))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    with item.path.open("rb") as f:
                        while True:
                            chunk = f.read(CHUNK_SIZE)
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                except OSError:
                    pass

        class _ReusableServer(ThreadingHTTPServer):
            allow_reuse_address = True
            daemon_threads = True

        httpd = _ReusableServer((self.host, self.port), _Handler)
        self.port = httpd.server_address[1]
        self._httpd = httpd
        self._thread = threading.Thread(target=httpd.serve_forever, name="fc-media-http", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        httpd = self._httpd
        if httpd is not None:
            httpd.shutdown()
            httpd.server_close()
            self._httpd = None
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None

    def register(self, kind: str, path: Path) -> MediaItem | None:
        if not path.is_file():
            return None
        try:
            size = path.stat().st_size
        except OSError:
            return None
        if size <= 0:
            return None
        media_id = secrets.token_hex(8)
        item = MediaItem(id=media_id, kind=kind, name=path.name, path=path, size=size)
        with self._lock:
            self._items[media_id] = item
            self._items.move_to_end(media_id)
            while len(self._items) > MAX_ITEMS:
                self._items.popitem(last=False)
            self._latest = item
        return item

    def get(self, media_id: str) -> MediaItem | None:
        with self._lock:
            return self._items.get(media_id)

    def latest_payload(self, local_ip: str) -> dict[str, Any] | None:
        with self._lock:
            if self._latest is None:
                return None
            return self._latest.to_payload(local_ip, self.port)

    def watch_new_video(
        self,
        started_at: float,
        on_found: Callable[[MediaItem], None],
        timeout_sec: float = 15.0,
        poll_sec: float = 0.5,
    ) -> None:
        """Poll Game Bar capture folders until the newest MP4 stops growing, then register it."""

        def _worker() -> None:
            deadline = time.monotonic() + timeout_sec
            last_candidate: tuple[Path, int] | None = None
            stable_hits = 0

            while not self._stop_event.is_set() and time.monotonic() < deadline:
                newest: tuple[float, Path, int] | None = None
                for directory in self._video_dirs:
                    if not directory.is_dir():
                        continue
                    try:
                        entries = list(directory.glob("*.mp4"))
                    except OSError:
                        continue
                    for p in entries:
                        try:
                            st = p.stat()
                        except OSError:
                            continue
                        if st.st_size <= 0 or st.st_mtime < started_at - 2.0:
                            continue
                        if newest is None or st.st_mtime > newest[0]:
                            newest = (st.st_mtime, p, st.st_size)

                if newest is not None:
                    _, cand_path, cand_size = newest
                    if last_candidate is not None and last_candidate == (cand_path, cand_size):
                        stable_hits += 1
                    else:
                        last_candidate = (cand_path, cand_size)
                        stable_hits = 0

                    if stable_hits >= 1:
                        item = self.register("video", cand_path)
                        if item is not None:
                            on_found(item)
                        return

                self._stop_event.wait(poll_sec)

        threading.Thread(target=_worker, name="fc-video-watch", daemon=True).start()
