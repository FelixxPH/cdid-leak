"""Dual HTTP/HTTPS + RFC 6455 WebSocket server hosting the web-based phone controller."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import mimetypes
import socket
import socketserver
import ssl
import struct
import sys
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from . import __version__
from .controller import FreecamController
from .media_hub import MediaHub
from .protocol import encode_status, parse_packet
from .tls_cert import ensure_lan_certificate
from .window_focus import find_roblox_hwnd

WEB_HTTP_PORT = 5007
WEB_HTTPS_PORT = 5443
_WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
_MAX_WS_PAYLOAD = 65536
_CHUNK_SIZE = 65536

_STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/logo.svg": ("logo.svg", "image/svg+xml"),
}


def find_web_ui_dir() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    return base / "web_ui"


def _ws_accept_key(client_key: str) -> str:
    raw = (client_key.strip() + _WS_GUID).encode("ascii")
    return base64.b64encode(hashlib.sha1(raw).digest()).decode("ascii")


def _ws_encode_frame(opcode: int, payload: bytes) -> bytes:
    length = len(payload)
    lead = 0x80 | (opcode & 0x0F)
    if length < 126:
        header = bytes((lead, length))
    elif length < 65536:
        header = struct.pack("!BBH", lead, 126, length)
    else:
        header = struct.pack("!BBQ", lead, 127, length)
    return header + payload


def _ws_encode_text(text: str) -> bytes:
    return _ws_encode_frame(0x1, text.encode("utf-8"))


def _ws_encode_binary(payload: bytes) -> bytes:
    return _ws_encode_frame(0x2, payload)


def _recv_exact(sock: socket.socket, n: int) -> bytes | None:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            return None
        buf.extend(chunk)
    return bytes(buf)


def _ws_read_frame(sock: socket.socket) -> tuple[int, bytes] | None:
    hdr = _recv_exact(sock, 2)
    if hdr is None:
        return None
    b0, b1 = hdr[0], hdr[1]
    opcode = b0 & 0x0F
    masked = bool(b1 & 0x80)
    length = b1 & 0x7F
    if length == 126:
        ext = _recv_exact(sock, 2)
        if ext is None:
            return None
        length = struct.unpack("!H", ext)[0]
    elif length == 127:
        ext = _recv_exact(sock, 8)
        if ext is None:
            return None
        length = struct.unpack("!Q", ext)[0]
    if length > _MAX_WS_PAYLOAD:
        return None
    mask = _recv_exact(sock, 4) if masked else b""
    if masked and mask is None:
        return None
    payload = _recv_exact(sock, length) if length > 0 else b""
    if payload is None:
        return None
    if masked and mask:
        payload = bytes(payload[i] ^ mask[i & 3] for i in range(length))
    return (opcode, payload)


class _ReusableTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, server_address, handler_cls, web_server: "WebControllerServer", is_tls: bool):
        self.web_server = web_server
        self.is_tls = is_tls
        super().__init__(server_address, handler_cls)


class _WebRequestHandler(socketserver.BaseRequestHandler):
    def _send_response(
        self,
        status_line: str,
        content_type: str,
        body: bytes,
        extra_headers: list[tuple[str, str]] | None = None,
    ) -> None:
        lines = [
            f"HTTP/1.1 {status_line}",
            f"Content-Type: {content_type}",
            f"Content-Length: {len(body)}",
            "Cache-Control: no-store",
            "X-Content-Type-Options: nosniff",
            "Connection: close",
        ]
        if extra_headers:
            for k, v in extra_headers:
                lines.append(f"{k}: {v}")
        raw = ("\r\n".join(lines) + "\r\n\r\n").encode("ascii") + body
        try:
            self.request.sendall(raw)
        except OSError:
            pass

    def handle(self) -> None:
        self.request.settimeout(5.0)
        ws: WebControllerServer = self.server.web_server  # type: ignore[attr-defined]
        is_tls: bool = self.server.is_tls  # type: ignore[attr-defined]
        try:
            head = b""
            while b"\r\n\r\n" not in head:
                chunk = self.request.recv(4096)
                if not chunk:
                    return
                head += chunk
                if len(head) > 16384:
                    return
        except OSError:
            return

        header_bytes, _, leftover = head.partition(b"\r\n\r\n")
        lines = header_bytes.decode("latin-1", errors="replace").split("\r\n")
        if not lines:
            return
        parts = lines[0].split(" ")
        if len(parts) < 2:
            return
        method, raw_target = parts[0].upper(), parts[1]
        if method not in ("GET", "HEAD"):
            self._send_response("405 Method Not Allowed", "text/plain", b"Method Not Allowed")
            return

        headers: dict[str, str] = {}
        for line in lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip().lower()] = v.strip()

        parsed = urlsplit(raw_target)
        clean_path = parsed.path
        query = parse_qs(parsed.query)
        supplied_code = (query.get("code", [""])[0] or headers.get("x-access-code", "")).strip().upper()
        client_id = query.get("client_id", [""])[0].strip()[:64]

        if clean_path in ("/ws", "/ws-stream") and headers.get("upgrade", "").lower() == "websocket":
            ws_key = headers.get("sec-websocket-key", "")
            if not ws_key:
                self._send_response("400 Bad Request", "text/plain", b"Missing Sec-WebSocket-Key")
                return
            if not ws.verify_code(supplied_code):
                self._send_response("401 Unauthorized", "text/plain", b"Invalid access code")
                return

            if clean_path == "/ws":
                with ws._session_lock:
                    if ws._active_ws_sock is not None:
                        self._send_response("409 Conflict", "text/plain", b"Session limit reached (max 1)")
                        return
                    ws._active_ws_sock = self.request
                    ws._active_ws_client_id = client_id
            else:
                with ws._session_lock:
                    active_cid = ws._active_ws_client_id
                    if ws._active_ws_sock is not None and active_cid and client_id and client_id != active_cid:
                        self._send_response("409 Conflict", "text/plain", b"Session limit reached (max 1)")
                        return
                    if ws._active_stream_sock is not None and (
                        ws._active_ws_sock is not None and active_cid and client_id != active_cid
                    ):
                        self._send_response("409 Conflict", "text/plain", b"Session limit reached (max 1)")
                        return
                    old_stream = ws._active_stream_sock
                    ws._active_stream_sock = self.request
                if old_stream is not None and old_stream is not self.request:
                    try:
                        old_stream.close()
                    except OSError:
                        pass

            accept = _ws_accept_key(ws_key)
            resp = (
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
            ).encode("ascii")
            try:
                self.request.sendall(resp)
            except OSError:
                with ws._session_lock:
                    if clean_path == "/ws" and ws._active_ws_sock is self.request:
                        ws._active_ws_sock = None
                        ws._active_ws_client_id = ""
                    elif clean_path == "/ws-stream" and ws._active_stream_sock is self.request:
                        ws._active_stream_sock = None
                return
            if clean_path == "/ws-stream":
                self._handle_video_websocket(ws)
            else:
                self._handle_websocket(ws, is_tls, leftover)
            return

        if clean_path == "/api/info":
            snap = ws.controller.snapshot()
            info = {
                "version": __version__,
                "ip": ws.get_local_ip(),
                "http_port": ws.http_port,
                "https_port": ws.https_port,
                "https_enabled": ws.https_enabled,
                "roblox_focused": snap.roblox_focused,
                "roblox_running": ws.roblox_running,
                "connected": snap.connected,
                "transport": snap.transport,
                "requires_code": bool(ws.access_code),
                "code_valid": ws.verify_code(supplied_code),
                "session_busy": ws.has_active_session(),
                "update_version": ws.latest_update_version,
            }
            body = json.dumps(info, separators=(",", ":")).encode("utf-8")
            self._send_response("200 OK", "application/json; charset=utf-8", body if method == "GET" else b"")
            return

        if clean_path == "/frame.jpg":
            if not ws.verify_code(supplied_code):
                self._send_response("403 Forbidden", "text/plain", b"Invalid access code")
                return
            frame = ws.media_hub._get_preview_frame()
            if frame is None:
                self._send_response("204 No Content", "text/plain", b"")
                return
            data, mime = frame
            self._send_response("200 OK", mime, data if method == "GET" else b"")
            return

        if clean_path.startswith("/media/"):
            if not ws.verify_code(supplied_code):
                self._send_response("403 Forbidden", "text/plain", b"Invalid access code")
                return
            media_id = clean_path[len("/media/") :]
            if not media_id.isalnum() or len(media_id) > 32:
                self._send_response("404 Not Found", "text/plain", b"Not Found")
                return
            item = ws.media_hub.get(media_id)
            if item is None or not item.path.is_file():
                self._send_response("404 Not Found", "text/plain", b"Not Found")
                return
            try:
                file_size = item.path.stat().st_size
                mime = "image/png" if item.kind == "photo" else "video/mp4"
                disp = f'attachment; filename="{item.name}"' if query.get("download") else "inline"
                hdr = (
                    "HTTP/1.1 200 OK\r\n"
                    f"Content-Type: {mime}\r\n"
                    f"Content-Length: {file_size}\r\n"
                    f"Content-Disposition: {disp}\r\n"
                    "Cache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n"
                ).encode("ascii")
                self.request.sendall(hdr)
                if method == "GET":
                    with item.path.open("rb") as f:
                        while True:
                            chunk = f.read(_CHUNK_SIZE)
                            if not chunk:
                                break
                            self.request.sendall(chunk)
            except OSError:
                pass
            return

        if clean_path in _STATIC_FILES:
            filename, mime = _STATIC_FILES[clean_path]
            file_path = ws.static_dir / filename
            if file_path.is_file():
                body = file_path.read_bytes()
                self._send_response("200 OK", mime, body if method == "GET" else b"")
                return

        if clean_path == "/favicon.ico":
            self._send_response("204 No Content", "image/x-icon", b"")
            return

        # Fallback for any unknown static asset name strictly inside web_ui.
        safe_name = clean_path.lstrip("/")
        if "/" not in safe_name and "\\" not in safe_name and safe_name:
            cand = ws.static_dir / safe_name
            if cand.is_file():
                mime = mimetypes.guess_type(cand.name)[0] or "application/octet-stream"
                self._send_response("200 OK", mime, cand.read_bytes() if method == "GET" else b"")
                return

        self._send_response("404 Not Found", "text/plain", b"Not Found")

    def _build_status_text(self, ws: WebControllerServer, status: dict[str, Any], host_ip: str) -> str:
        last_media = ws.media_hub.latest_payload(host_ip)
        if last_media is not None:
            # Return relative URL so the phone fetches media over the same origin (HTTPS or HTTP).
            last_media = dict(last_media)
            last_media["url"] = f"/media/{last_media['id']}"
        raw = encode_status(
            roblox_focused=status["roblox_focused"],
            connected=status["connected"],
            auto_freecam_triggered=status["auto_freecam_triggered"],
            active_keys=status["keys"],
            ping_ts=status.get("ping_ts"),
            message=status.get("message", ""),
            recording=status.get("recording", False),
            last_media=last_media,
            preview_url="/frame.jpg",
            roblox_running=status["roblox_focused"] or ws.roblox_running,
            recording_busy=status.get("recording_busy", False),
            rejected=status.get("rejected", ""),
            ui_state=status.get("ui_state", ""),
            cam_rot=status.get("cam_rot"),
            target=status.get("target"),
            scan=status.get("scan"),
        )
        return raw.decode("utf-8")

    def _handle_video_websocket(self, ws: WebControllerServer) -> None:
        sock = self.request
        sock.settimeout(0.5)
        try:
            while not ws._stop_event.is_set():
                try:
                    frame = _ws_read_frame(sock)
                except socket.timeout:
                    continue
                except OSError:
                    break

                if frame is None:
                    break
                opcode, payload = frame
                if opcode == 0x8:  # close
                    break
                if opcode == 0x9:  # ping -> pong
                    try:
                        sock.sendall(bytes((0x8A, len(payload))) + payload)
                    except OSError:
                        break
                    continue
                if opcode in (0x1, 0x2):
                    preview = ws.media_hub._get_preview_frame()
                    data = preview[0] if preview is not None else b""
                    try:
                        sock.sendall(_ws_encode_binary(data))
                    except OSError:
                        break
        except OSError:
            pass
        finally:
            with ws._session_lock:
                if ws._active_stream_sock is self.request:
                    ws._active_stream_sock = None

    def _handle_websocket(self, ws: WebControllerServer, is_tls: bool, _leftover: bytes) -> None:
        sock = self.request
        sock.settimeout(0.25)
        addr = (str(self.client_address[0]), int(self.client_address[1]))
        host_ip = ws.get_local_ip()
        send_lock = threading.Lock()
        transport_label = "WSS" if is_tls else "WS"
        last_push = 0.0

        def send_text(text: str) -> bool:
            frame = _ws_encode_text(text)
            with send_lock:
                try:
                    sock.sendall(frame)
                    return True
                except OSError:
                    return False

        def push_snapshot() -> bool:
            snap = ws.controller.snapshot()
            st = {
                "roblox_focused": snap.roblox_focused,
                "connected": snap.connected,
                "auto_freecam_triggered": snap.auto_freecam_triggered,
                "recording": snap.recording,
                "recording_busy": snap.recording_busy,
                "keys": list(snap.active_keys),
                "message": snap.last_message,
                "ui_state": snap.ui_state,
                "cam_rot": {
                    "yaw": snap.cam_rot[0],
                    "pitch": snap.cam_rot[1],
                    "roll": snap.cam_rot[2],
                    "conf": snap.cam_rot[3],
                },
                "target": {
                    "locked": snap.target_state[0],
                    "x": snap.target_state[1],
                    "y": snap.target_state[2],
                    "conf": snap.target_state[3],
                    "w": snap.target_box[0],
                    "h": snap.target_box[1],
                    "vx": snap.target_vel[0],
                    "vy": snap.target_vel[1],
                    "state": snap.target_mode,
                },
                "scan": {
                    "inliers": snap.scan_inliers,
                    "dir": snap.scan_dir,
                    "div": round(snap.scan_div, 4),
                    "pts": [
                        [p[0], p[1], p[2], p[3], 1 if p[4] else 0]
                        for p in snap.scan_points[:180]
                    ],
                },
            }
            return send_text(self._build_status_text(ws, st, host_ip))

        ws.controller.set_transport(transport_label)
        ws.controller.set_on_media_ready(lambda: push_snapshot())
        try:
            while not ws._stop_event.is_set():
                try:
                    frame = _ws_read_frame(sock)
                except socket.timeout:
                    now = time.monotonic()
                    if now - last_push >= 0.10:
                        last_push = now
                        if not push_snapshot():
                            break
                    continue
                except OSError:
                    break

                if frame is None:
                    break
                opcode, payload = frame
                if opcode == 0x8:  # close
                    break
                if opcode == 0x9:  # ping -> pong
                    with send_lock:
                        try:
                            sock.sendall(bytes((0x8A, len(payload))) + payload)
                        except OSError:
                            break
                    continue
                if opcode != 0x1:  # ignore non-text
                    continue

                pkt = parse_packet(payload)
                if not pkt:
                    continue
                if ws.access_code and "code" not in pkt:
                    pkt["code"] = ws.access_code
                ws.controller.set_transport(transport_label)
                pkt_type = pkt["type"]
                if pkt_type == "hello":
                    st = ws.controller.handle_hello(pkt, addr)
                    send_text(self._build_status_text(ws, st, host_ip))
                    last_push = time.monotonic()
                elif pkt_type == "input":
                    st = ws.controller.handle_input(pkt, addr)
                    if st is not None:
                        now = time.monotonic()
                        if now - last_push >= 0.10:
                            last_push = now
                            send_text(self._build_status_text(ws, st, host_ip))
                elif pkt_type == "action":
                    st = ws.controller.handle_action(pkt, addr)
                    send_text(self._build_status_text(ws, st, host_ip))
                    last_push = time.monotonic()
                elif pkt_type == "ping":
                    st = ws.controller.handle_ping(pkt, addr)
                    send_text(self._build_status_text(ws, st, host_ip))
                    last_push = time.monotonic()
                elif pkt_type == "bye":
                    st = ws.controller.handle_bye(addr)
                    send_text(self._build_status_text(ws, st, host_ip))
                    break
        finally:
            old_stream = None
            with ws._session_lock:
                if ws._active_ws_sock is self.request:
                    ws._active_ws_sock = None
                    ws._active_ws_client_id = ""
                    old_stream = ws._active_stream_sock
                    ws._active_stream_sock = None
            if old_stream is not None:
                try:
                    old_stream.close()
                except OSError:
                    pass
            ws.controller.handle_bye(addr)
            ws.controller.set_transport("Idle")


class WebControllerServer:
    def __init__(
        self,
        controller: FreecamController,
        media_hub: MediaHub,
        local_ip_provider,
        host: str = "0.0.0.0",
        http_port: int = WEB_HTTP_PORT,
        https_port: int = WEB_HTTPS_PORT,
        enable_https: bool = True,
        static_dir: Path | None = None,
        access_code: str | None = None,
    ) -> None:
        self.controller = controller
        self.media_hub = media_hub
        self._local_ip_provider = local_ip_provider
        self.host = host
        self.http_port = http_port
        self.https_port = https_port
        self.enable_https = enable_https
        self.static_dir = static_dir if static_dir is not None else find_web_ui_dir()
        self._explicit_access_code = access_code.strip().upper() if access_code is not None else None
        self._session_lock = threading.Lock()
        self._active_ws_sock: socket.socket | None = None
        self._active_ws_client_id = ""
        self._active_stream_sock: socket.socket | None = None
        self.https_enabled = False
        self.roblox_running = False
        self.latest_update_version = ""
        self._stop_event = threading.Event()
        self._http_server: _ReusableTCPServer | None = None
        self._https_server: _ReusableTCPServer | None = None
        self._threads: list[threading.Thread] = []

    @property
    def access_code(self) -> str:
        if self._explicit_access_code is not None:
            return self._explicit_access_code
        return self.controller.access_code

    def verify_code(self, supplied: str | None) -> bool:
        expected = self.access_code
        if not expected:
            return True
        candidate = (supplied or "").strip().upper()
        if not candidate:
            return False
        return hmac.compare_digest(candidate.encode("utf-8"), expected.encode("utf-8"))

    def has_active_session(self) -> bool:
        with self._session_lock:
            if self._active_ws_sock is not None:
                return True
        return self.controller.snapshot().connected

    def kick_active_session(self, reason: str = "Sesi diputus dari PC") -> None:
        with self._session_lock:
            ctrl_sock = self._active_ws_sock
            stream_sock = self._active_stream_sock
            self._active_ws_sock = None
            self._active_ws_client_id = ""
            self._active_stream_sock = None
        for s in (ctrl_sock, stream_sock):
            if s is not None:
                try:
                    s.close()
                except OSError:
                    pass
        self.controller.force_disconnect(reason)

    def get_local_ip(self) -> str:
        return str(self._local_ip_provider())

    def access_url(self) -> str:
        ip = self.get_local_ip()
        base = f"https://{ip}:{self.https_port}" if self.https_enabled else f"http://{ip}:{self.http_port}"
        code = self.access_code
        return f"{base}/?code={code}" if code else base

    def start(self) -> None:
        if self._threads:
            return
        self._stop_event.clear()

        http_srv = _ReusableTCPServer((self.host, self.http_port), _WebRequestHandler, self, is_tls=False)
        self.http_port = http_srv.server_address[1]
        self._http_server = http_srv
        self._threads.append(
            threading.Thread(target=http_srv.serve_forever, name="fc-web-http", daemon=True)
        )

        if self.enable_https:
            cert_pair = ensure_lan_certificate(self.get_local_ip())
            if cert_pair is not None:
                try:
                    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                    ctx.load_cert_chain(certfile=str(cert_pair[0]), keyfile=str(cert_pair[1]))
                    https_srv = _ReusableTCPServer((self.host, self.https_port), _WebRequestHandler, self, is_tls=True)
                    https_srv.socket = ctx.wrap_socket(https_srv.socket, server_side=True)
                    self.https_port = https_srv.server_address[1]
                    self._https_server = https_srv
                    self.https_enabled = True
                    self._threads.append(
                        threading.Thread(target=https_srv.serve_forever, name="fc-web-https", daemon=True)
                    )
                except OSError:
                    self.https_enabled = False

        self._threads.append(
            threading.Thread(target=self._roblox_scan_loop, name="fc-roblox-scan", daemon=True)
        )
        for t in self._threads:
            t.start()

    def _roblox_scan_loop(self) -> None:
        while not self._stop_event.is_set():
            self.roblox_running = find_roblox_hwnd() != 0
            self._stop_event.wait(1.0)

    def stop(self) -> None:
        self._stop_event.set()
        for srv in (self._http_server, self._https_server):
            if srv is not None:
                try:
                    srv.shutdown()
                    srv.server_close()
                except OSError:
                    pass
        self._http_server = None
        self._https_server = None
        self.https_enabled = False
        for t in self._threads:
            t.join(timeout=1.0)
        self._threads.clear()
