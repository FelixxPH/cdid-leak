"""Optional Bluetooth Classic RFCOMM server for direct PC-phone pairing fallback."""

from __future__ import annotations

import socket
import threading
from typing import Any

from .controller import FreecamController
from .protocol import MAX_PACKET_BYTES, encode_status, parse_packet

BT_RFCOMM_CHANNEL = 4


class BluetoothServer:
    def __init__(self, controller: FreecamController, channel: int = BT_RFCOMM_CHANNEL) -> None:
        self.controller = controller
        self.channel = channel
        self.available = False
        self._stop_event = threading.Event()
        self._listen_sock: socket.socket | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> bool:
        if not hasattr(socket, "AF_BLUETOOTH") or not hasattr(socket, "BTPROTO_RFCOMM"):
            self.available = False
            return False
        if self._thread is not None:
            return self.available
        sock = None
        try:
            sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
            sock.settimeout(0.5)
            sock.bind(("00:00:00:00:00:00", self.channel))
            sock.listen(1)
        except OSError:
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
            self.available = False
            return False

        self._stop_event.clear()
        self._listen_sock = sock
        self.available = True
        self._thread = threading.Thread(target=self._accept_loop, name="fc-bt-rfcomm", daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        self._stop_event.set()
        if self._listen_sock is not None:
            try:
                self._listen_sock.close()
            except OSError:
                pass
            self._listen_sock = None
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None
        self.available = False

    def _send_status(self, conn: socket.socket, status: dict[str, Any]) -> None:
        payload = encode_status(
            roblox_focused=status["roblox_focused"],
            connected=status["connected"],
            auto_freecam_triggered=status["auto_freecam_triggered"],
            active_keys=status["keys"],
            ping_ts=status.get("ping_ts"),
            message=status.get("message", ""),
            recording=status.get("recording", False),
        )
        conn.sendall(payload + b"\n")

    def _accept_loop(self) -> None:
        listen_sock = self._listen_sock
        if listen_sock is None:
            return
        while not self._stop_event.is_set():
            try:
                conn, peer = listen_sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break

            peer_addr = (str(peer[0]), int(peer[1]))
            conn.settimeout(0.5)
            try:
                self._handle_client(conn, peer_addr)
            finally:
                try:
                    conn.close()
                except OSError:
                    pass
                self.controller.handle_bye(peer_addr)

    def _handle_client(self, conn: socket.socket, addr: tuple[str, int]) -> None:
        buf = bytearray()
        while not self._stop_event.is_set():
            try:
                chunk = conn.recv(2048)
            except socket.timeout:
                continue
            except OSError:
                break
            if not chunk:
                break
            buf.extend(chunk)
            if len(buf) > MAX_PACKET_BYTES * 8:
                buf.clear()
                continue

            while b"\n" in buf:
                line, _, rest = buf.partition(b"\n")
                buf = bytearray(rest)
                pkt = parse_packet(bytes(line).strip())
                if not pkt:
                    continue
                pkt_type = pkt["type"]
                try:
                    if pkt_type == "hello":
                        self._send_status(conn, self.controller.handle_hello(pkt, addr))
                    elif pkt_type == "input":
                        status = self.controller.handle_input(pkt, addr)
                        if status is not None and (pkt["seq"] % 12 == 0):
                            self._send_status(conn, status)
                    elif pkt_type == "action":
                        self._send_status(conn, self.controller.handle_action(pkt, addr))
                    elif pkt_type == "ping":
                        self._send_status(conn, self.controller.handle_ping(pkt, addr))
                    elif pkt_type == "bye":
                        self._send_status(conn, self.controller.handle_bye(addr))
                        return
                except OSError:
                    return
