"""UDP discovery and low-latency control server."""

from __future__ import annotations

import socket
import threading
import time
from typing import Any

from .controller import ControllerSnapshot, FreecamController
from .media_hub import MediaHub
from .window_focus import find_roblox_hwnd
from .protocol import (
    CONTROL_PORT,
    DISCOVERY_PORT,
    MAX_PACKET_BYTES,
    encode_discover_ack,
    encode_status,
    parse_packet,
)

SOCKET_TIMEOUT_SEC = 0.2
WATCHDOG_INTERVAL_SEC = 0.05
STATUS_THROTTLE_SEC = 0.2


def get_local_ip_for(peer_ip: str = "8.8.8.8") -> str:
    """Resolve the local LAN IPv4 address on the interface facing peer_ip."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect((peer_ip, 9))
        return sock.getsockname()[0]
    except OSError:
        try:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
        except OSError:
            return "127.0.0.1"
    finally:
        sock.close()


class FreecamServer:
    def __init__(
        self,
        controller: FreecamController,
        host: str = "0.0.0.0",
        discovery_port: int = DISCOVERY_PORT,
        control_port: int = CONTROL_PORT,
        media_hub: MediaHub | None = None,
        start_media_hub: bool = True,
    ) -> None:
        self.controller = controller
        self.host = host
        self.discovery_port = discovery_port
        self.control_port = control_port
        self.media_hub = media_hub
        self._start_media_hub = start_media_hub
        self.host_name = socket.gethostname() or "PC"
        self.controller.set_on_media_ready(self._push_latest_status)

        self._stop_event = threading.Event()
        self._discovery_sock: socket.socket | None = None
        self._control_sock: socket.socket | None = None
        self._threads: list[threading.Thread] = []
        self._last_status_sent_at = 0.0
        self._last_sent_focus: bool | None = None
        self._last_peer_addr: tuple[str, int] | None = None
        self._last_beacon_at = 0.0
        self._last_roblox_running = False
        self._last_roblox_scan_at = 0.0

    def start(self) -> None:
        if self._threads:
            return
        self._stop_event.clear()

        disc = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        disc.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        disc.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        disc.settimeout(SOCKET_TIMEOUT_SEC)
        disc.bind((self.host, self.discovery_port))
        self._discovery_sock = disc
        self.discovery_port = disc.getsockname()[1]

        ctrl = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        ctrl.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        ctrl.settimeout(SOCKET_TIMEOUT_SEC)
        ctrl.bind((self.host, self.control_port))
        self._control_sock = ctrl
        self.control_port = ctrl.getsockname()[1]

        if self.media_hub is not None and self._start_media_hub:
            self.media_hub.start()

        self._threads = [
            threading.Thread(target=self._discovery_loop, name="fc-discovery", daemon=True),
            threading.Thread(target=self._control_loop, name="fc-control", daemon=True),
            threading.Thread(target=self._watchdog_loop, name="fc-watchdog", daemon=True),
        ]
        for t in self._threads:
            t.start()

    def stop(self) -> None:
        self._stop_event.set()
        for t in self._threads:
            t.join(timeout=1.0)
        self._threads.clear()

        for sock in (self._discovery_sock, self._control_sock):
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
        self._discovery_sock = None
        self._control_sock = None
        if self.media_hub is not None and self._start_media_hub:
            self.media_hub.stop()
        self.controller.release_all("Server dihentikan")

    def _push_latest_status(self) -> None:
        peer = self._last_peer_addr
        if peer is None:
            return
        snap = self.controller.snapshot()
        self._send_status(
            peer,
            {
                "roblox_focused": snap.roblox_focused,
                "connected": snap.connected,
                "auto_freecam_triggered": snap.auto_freecam_triggered,
                "recording": snap.recording,
                "keys": list(snap.active_keys),
                "message": snap.last_message,
                "ui_state": snap.ui_state,
            },
        )

    def snapshot(self) -> ControllerSnapshot:
        return self.controller.snapshot()

    def _send_status(self, addr: tuple[str, int], status: dict[str, Any]) -> None:
        sock = self._control_sock
        if sock is None:
            return
        last_media = None
        preview_url = ""
        if self.media_hub is not None:
            local_ip = get_local_ip_for(addr[0])
            last_media = self.media_hub.latest_payload(local_ip)
            preview_url = self.media_hub.preview_url(local_ip)

        payload = encode_status(
            roblox_focused=status["roblox_focused"],
            connected=status["connected"],
            auto_freecam_triggered=status["auto_freecam_triggered"],
            active_keys=status["keys"],
            ping_ts=status.get("ping_ts"),
            message=status.get("message", ""),
            recording=status.get("recording", False),
            last_media=last_media,
            preview_url=preview_url,
            roblox_running=status["roblox_focused"] or self._last_roblox_running,
            ui_state=status.get("ui_state", ""),
        )
        try:
            sock.sendto(payload, addr)
        except OSError:
            pass
        self._last_status_sent_at = time.monotonic()
        self._last_sent_focus = status["roblox_focused"]

    def _discovery_loop(self) -> None:
        sock = self._discovery_sock
        if sock is None:
            return
        while not self._stop_event.is_set():
            try:
                raw, addr = sock.recvfrom(MAX_PACKET_BYTES + 64)
            except socket.timeout:
                continue
            except OSError:
                break

            pkt = parse_packet(raw)
            if not pkt or pkt["type"] != "discover":
                continue

            local_ip = get_local_ip_for(addr[0])
            snap = self.controller.snapshot()
            reply = encode_discover_ack(
                host_name=self.host_name,
                ip=local_ip,
                control_port=self.control_port,
                roblox_focused=snap.roblox_focused,
            )
            try:
                sock.sendto(reply, addr)
            except OSError:
                pass

    def _control_loop(self) -> None:
        sock = self._control_sock
        if sock is None:
            return
        while not self._stop_event.is_set():
            try:
                raw, addr = sock.recvfrom(MAX_PACKET_BYTES + 64)
            except socket.timeout:
                continue
            except OSError:
                break

            pkt = parse_packet(raw)
            if not pkt:
                continue

            pkt_type = pkt["type"]
            if pkt_type == "hello":
                self._last_peer_addr = addr
                status = self.controller.handle_hello(pkt, addr)
                self._send_status(addr, status)
            elif pkt_type == "input":
                self._last_peer_addr = addr
                status = self.controller.handle_input(pkt, addr)
                if status is None:
                    continue
                now = time.monotonic()
                focus_changed = self._last_sent_focus != status["roblox_focused"]
                if focus_changed or (now - self._last_status_sent_at) >= STATUS_THROTTLE_SEC:
                    self._send_status(addr, status)
            elif pkt_type == "action":
                self._last_peer_addr = addr
                status = self.controller.handle_action(pkt, addr)
                self._send_status(addr, status)
            elif pkt_type == "ping":
                self._last_peer_addr = addr
                status = self.controller.handle_ping(pkt, addr)
                self._send_status(addr, status)
            elif pkt_type == "bye":
                status = self.controller.handle_bye(addr)
                self._send_status(addr, status)
                if self._last_peer_addr == addr:
                    self._last_peer_addr = None

    def _watchdog_loop(self) -> None:
        while not self._stop_event.is_set():
            changed = self.controller.tick_watchdog()
            if changed and self._last_peer_addr is not None:
                snap = self.controller.snapshot()
                self._send_status(
                    self._last_peer_addr,
                    {
                        "roblox_focused": snap.roblox_focused,
                        "connected": snap.connected,
                        "auto_freecam_triggered": snap.auto_freecam_triggered,
                        "recording": snap.recording,
                        "keys": list(snap.active_keys),
                        "message": snap.last_message,
                    },
                )

            now = time.monotonic()
            if (now - self._last_roblox_scan_at) >= 1.0:
                self._last_roblox_scan_at = now
                self._last_roblox_running = find_roblox_hwnd() != 0
            snap = self.controller.snapshot()
            if not snap.connected and self._discovery_sock is not None and (now - self._last_beacon_at) >= 1.5:
                self._last_beacon_at = now
                beacon = encode_discover_ack(
                    host_name=self.host_name,
                    ip=get_local_ip_for(),
                    control_port=self.control_port,
                    roblox_focused=snap.roblox_focused,
                )
                try:
                    self._discovery_sock.sendto(beacon, ("255.255.255.255", self.discovery_port))
                except OSError:
                    pass
            self._stop_event.wait(WATCHDOG_INTERVAL_SEC)
