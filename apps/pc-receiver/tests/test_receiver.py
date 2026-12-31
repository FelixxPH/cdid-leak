from __future__ import annotations

import json
import socket
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from freecam_receiver import capture, permissions
from freecam_receiver.media_hub import MediaHub
from freecam_receiver.controller import FreecamController
from freecam_receiver.protocol import (
    HEARTBEAT_TIMEOUT_SEC,
    MAX_PACKET_BYTES,
    parse_packet,
)
from freecam_receiver.server import FreecamServer
from freecam_receiver.window_focus import FocusInfo, is_roblox_window
from unittest.mock import patch


class FakeDriver:
    def __init__(self) -> None:
        self.held_keys: set[str] = set()
        self.rmb_held = False
        self.events: list[tuple] = []

    def key_down(self, key: str) -> None:
        if key not in self.held_keys:
            self.held_keys.add(key)
            self.events.append(("down", key))

    def key_up(self, key: str) -> None:
        if key in self.held_keys:
            self.held_keys.discard(key)
            self.events.append(("up", key))

    def mouse_move_relative(self, dx: int, dy: int) -> None:
        self.events.append(("move", dx, dy))

    def mouse_right_down(self) -> None:
        if not self.rmb_held:
            self.rmb_held = True
            self.events.append(("rmb_down",))

    def mouse_right_up(self) -> None:
        if self.rmb_held:
            self.rmb_held = False
            self.events.append(("rmb_up",))

    def mouse_wheel(self, steps: int) -> None:
        self.events.append(("wheel", steps))

    def send_win_alt_r(self) -> None:
        self.events.append(("win_alt_r",))

    def release_all(self) -> None:
        for key in list(self.held_keys):
            self.key_up(key)
        if self.rmb_held:
            self.mouse_right_up()
        self.events.append(("release_all",))


class ProtocolTests(unittest.TestCase):
    def test_rejects_empty_malformed_and_oversized(self) -> None:
        self.assertIsNone(parse_packet(b""))
        self.assertIsNone(parse_packet(b"{bad json"))
        self.assertIsNone(parse_packet(b"x" * (MAX_PACKET_BYTES + 1)))
        self.assertIsNone(parse_packet(b"[]"))
        self.assertIsNone(parse_packet(json.dumps({"v": 2, "type": "bye"}).encode()))

    def test_filters_disallowed_keys_and_rejects_non_finite_gyro(self) -> None:
        raw = json.dumps(
            {
                "v": 1,
                "type": "input",
                "seq": 1,
                "ts": 100,
                "keys": ["W", "ALT", "F4", "E", "SHIFT"],
                "gyro_dx": 250.0,
                "gyro_dy": -250.0,
                "gyro_on": True,
                "speed": "fast",
                "look_hold_rmb": True,
            }
        ).encode()
        pkt = parse_packet(raw)
        assert pkt is not None
        self.assertEqual(pkt["keys"], frozenset({"W", "E"}))
        self.assertEqual(pkt["gyro_dx"], 120.0)
        self.assertEqual(pkt["gyro_dy"], -120.0)

        nan_raw = b'{"v":1,"type":"input","seq":2,"ts":101,"keys":[],"gyro_dx":NaN,"gyro_dy":0,"gyro_on":true}'
        self.assertIsNone(parse_packet(nan_raw))

    def test_validates_and_clamps_zoom_delta(self) -> None:
        raw_ok = json.dumps(
            {"v": 1, "type": "input", "seq": 10, "ts": 200, "keys": [], "zoom_delta": 12}
        ).encode()
        pkt = parse_packet(raw_ok)
        assert pkt is not None
        self.assertEqual(pkt["zoom_delta"], 6)

        raw_neg = json.dumps(
            {"v": 1, "type": "input", "seq": 11, "ts": 201, "keys": [], "zoom_delta": -9}
        ).encode()
        pkt_neg = parse_packet(raw_neg)
        assert pkt_neg is not None
        self.assertEqual(pkt_neg["zoom_delta"], -6)

        raw_bad = json.dumps(
            {"v": 1, "type": "input", "seq": 12, "ts": 202, "keys": [], "zoom_delta": True}
        ).encode()
        self.assertIsNone(parse_packet(raw_bad))


class WindowFocusTests(unittest.TestCase):
    def test_matches_only_roblox_process(self) -> None:
        self.assertTrue(is_roblox_window("Roblox", "RobloxPlayerBeta.exe"))
        self.assertTrue(is_roblox_window("Place1", "RobloxStudioBeta.exe"))
        self.assertTrue(is_roblox_window("Roblox", "Windows10Universal.exe"))
        self.assertFalse(is_roblox_window("Roblox - Chrome", "chrome.exe"))
        self.assertFalse(is_roblox_window("Notepad", "notepad.exe"))


class ControllerTests(unittest.TestCase):
    def test_focus_isolation_and_auto_freecam_once(self) -> None:
        driver = FakeDriver()
        focused = {"value": True}
        now = {"t": 10.0}

        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(
                is_roblox=focused["value"],
                title="Roblox" if focused["value"] else "Chrome",
                process_name="RobloxPlayerBeta.exe" if focused["value"] else "chrome.exe",
            ),
            auto_freecam_enabled=True,
            look_hold_rmb=True,
            sleep_fn=lambda _s: None,
            clock_fn=lambda: now["t"],
        )

        addr = ("192.168.1.50", 5006)
        st1 = ctrl.handle_hello({"client_id": "phone-1"}, addr)
        self.assertTrue(st1["auto_freecam_triggered"])
        self.assertEqual(
            driver.events[:4],
            [("down", "LSHIFT"), ("down", "P"), ("up", "P"), ("up", "LSHIFT")],
        )

        driver.events.clear()
        ctrl.handle_hello({"client_id": "phone-1"}, addr)
        self.assertEqual(driver.events, [])

        ctrl.handle_input(
            {
                "seq": 1,
                "ts": 1,
                "keys": frozenset({"W", "E"}),
                "gyro_dx": 4.0,
                "gyro_dy": -2.0,
                "gyro_on": True,
                "speed": "slow",
                "look_hold_rmb": True,
            },
            addr,
        )
        self.assertEqual(driver.held_keys, {"W", "E", "LSHIFT"})
        self.assertTrue(driver.rmb_held)

        focused["value"] = False
        st_unfocused = ctrl.handle_input(
            {
                "seq": 2,
                "ts": 2,
                "keys": frozenset({"W", "D"}),
                "gyro_dx": 5.0,
                "gyro_dy": 5.0,
                "gyro_on": True,
                "speed": "normal",
                "look_hold_rmb": True,
            },
            addr,
        )
        self.assertFalse(st_unfocused["roblox_focused"])
        self.assertEqual(driver.held_keys, set())
        self.assertFalse(driver.rmb_held)

    def test_watchdog_releases_all_after_timeout(self) -> None:
        driver = FakeDriver()
        now = {"t": 0.0}
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
            clock_fn=lambda: now["t"],
        )
        addr = ("127.0.0.1", 5006)
        ctrl.handle_input(
            {
                "seq": 1,
                "ts": 1,
                "keys": frozenset({"W", "Z"}),
                "gyro_dx": 0.0,
                "gyro_dy": 0.0,
                "gyro_on": False,
                "speed": "normal",
                "look_hold_rmb": True,
            },
            addr,
        )
        self.assertEqual(driver.held_keys, {"W", "Z"})

        now["t"] = HEARTBEAT_TIMEOUT_SEC + 0.2
        changed = ctrl.tick_watchdog()
        self.assertTrue(changed)
        self.assertEqual(driver.held_keys, set())
        self.assertFalse(ctrl.snapshot().connected)

    def test_action_roll_reset_and_speed_wheel(self) -> None:
        driver = FakeDriver()
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
        )
        addr = ("127.0.0.1", 5006)
        ctrl.handle_action({"action": "reset_roll_r"}, addr)
        ctrl.handle_action({"action": "reset_roll_x"}, addr)
        ctrl.handle_action({"action": "speed_step_up"}, addr)
        ctrl.handle_action({"action": "speed_step_down"}, addr)
        self.assertEqual(
            driver.events,
            [
                ("down", "Z"),
                ("up", "Z"),
                ("down", "Z"),
                ("up", "Z"),
                ("down", "X"),
                ("up", "X"),
                ("wheel", 1),
                ("wheel", -1),
            ],
        )


    def test_zoom_delta_emits_wheel_only_when_focused(self) -> None:
        driver = FakeDriver()
        focused = {"value": True}
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(focused["value"], "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
        )
        addr = ("127.0.0.1", 5006)
        ctrl.handle_input(
            {
                "seq": 1,
                "ts": 1,
                "keys": frozenset(),
                "gyro_dx": 0.0,
                "gyro_dy": 0.0,
                "gyro_on": False,
                "speed": "normal",
                "look_hold_rmb": True,
                "zoom_delta": 2,
            },
            addr,
        )
        self.assertEqual(driver.events, [("wheel", 2)])

        driver.events.clear()
        focused["value"] = False
        ctrl.handle_input(
            {
                "seq": 2,
                "ts": 2,
                "keys": frozenset(),
                "gyro_dx": 0.0,
                "gyro_dy": 0.0,
                "gyro_on": False,
                "speed": "normal",
                "look_hold_rmb": True,
                "zoom_delta": -3,
            },
            addr,
        )
        self.assertEqual(driver.events, [])


class LoopbackServerTests(unittest.TestCase):
    def test_udp_discovery_and_ping_roundtrip(self) -> None:
        driver = FakeDriver()
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
        )
        server = FreecamServer(ctrl, host="127.0.0.1", discovery_port=0, control_port=0)
        server.start()
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(1.5)
        try:
            sock.sendto(
                json.dumps({"v": 1, "type": "discover", "app": "cdid-freecam"}).encode(),
                ("127.0.0.1", server.discovery_port),
            )
            ack_raw, _ = sock.recvfrom(1024)
            ack = json.loads(ack_raw.decode())
            self.assertEqual(ack["type"], "discover_ack")
            self.assertEqual(ack["port"], server.control_port)

            sock.sendto(
                json.dumps({"v": 1, "type": "ping", "ts": 123456}).encode(),
                ("127.0.0.1", server.control_port),
            )
            pong_raw, _ = sock.recvfrom(1024)
            pong = json.loads(pong_raw.decode())
            self.assertEqual(pong["type"], "status")
            self.assertEqual(pong["ping_ts"], 123456)
            self.assertTrue(pong["roblox_focused"])
        finally:
            sock.close()
            server.stop()


    def test_validates_action_aspect_and_capture(self) -> None:
        raw = json.dumps(
            {"v": 1, "type": "action", "seq": 1, "ts": 100, "action": "capture_photo", "aspect": "9:16"}
        ).encode()
        pkt = parse_packet(raw)
        assert pkt is not None
        self.assertEqual(pkt["action"], "capture_photo")
        self.assertEqual(pkt["aspect"], "9:16")

        raw_bad_aspect = json.dumps(
            {"v": 1, "type": "action", "seq": 2, "ts": 101, "action": "capture_photo", "aspect": "3:2"}
        ).encode()
        pkt2 = parse_packet(raw_bad_aspect)
        assert pkt2 is not None
        self.assertNotIn("aspect", pkt2)


class CaptureTests(unittest.TestCase):
    def test_compute_crop_box_ratios(self) -> None:
        self.assertEqual(capture.compute_crop_box(1920, 1080, "16:9"), (0, 0, 1920, 1080))
        x0, y0, cw, ch = capture.compute_crop_box(1920, 1080, "1:1")
        self.assertEqual((x0, y0, cw, ch), (420, 0, 1080, 1080))
        x1, y1, cw1, ch1 = capture.compute_crop_box(1920, 1080, "9:16")
        self.assertEqual(ch1, 1080)
        self.assertEqual(cw1, 608)

    def test_encode_png_rgb_signature(self) -> None:
        png = capture.encode_png_rgb(2, 2, bytes([255, 0, 0] * 4))
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertIn(b"IHDR", png)
        self.assertIn(b"IEND", png)

    def test_controller_photo_and_video_actions(self) -> None:
        driver = FakeDriver()
        captured: list[str] = []

        def fake_capture(aspect: str) -> Path:
            captured.append(aspect)
            return Path("CDID_test.png")

        focused = {"value": True}
        now = {"t": 10.0}
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(focused["value"], "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
            clock_fn=lambda: now["t"],
            photo_capturer=fake_capture,
        )
        addr = ("127.0.0.1", 5006)
        st_photo = ctrl.handle_action({"action": "capture_photo", "aspect": "21:9"}, addr)
        self.assertEqual(captured, ["21:9"])
        self.assertIn("CDID_test.png", st_photo["message"])

        st_rec_on = ctrl.handle_action({"action": "toggle_video"}, addr)
        self.assertTrue(st_rec_on["recording"])
        self.assertEqual(driver.events, [("win_alt_r",)])

        # Rapid spam inside cooldown must be ignored.
        st_spam = ctrl.handle_action({"action": "toggle_video"}, addr)
        self.assertTrue(st_spam["recording"])
        self.assertEqual(len(driver.events), 1)

        now["t"] += 2.0
        st_rec_off = ctrl.handle_action({"action": "toggle_video"}, addr)
        self.assertFalse(st_rec_off["recording"])

        focused["value"] = False
        ctrl.handle_action({"action": "capture_photo", "aspect": "1:1"}, addr)
        ctrl.handle_action({"action": "toggle_video"}, addr)
        self.assertEqual(captured, ["21:9"])
        self.assertEqual(len(driver.events), 2)

    def test_start_reset_stop_cine_chords(self) -> None:
        driver = FakeDriver()
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
        )
        addr = ("127.0.0.1", 5006)
        with patch("freecam_receiver.window_focus.focus_roblox_window", return_value=True):
            ctrl.handle_action({"action": "start_cine"}, addr)
        self.assertEqual(
            driver.events,
            [("down", "LSHIFT"), ("down", "L"), ("up", "L"), ("up", "LSHIFT")],
        )

        driver.events.clear()
        ctrl.handle_action({"action": "reset_cine"}, addr)
        self.assertEqual(
            driver.events,
            [
                ("release_all",),
                ("down", "LSHIFT"), ("down", "L"), ("up", "L"), ("up", "LSHIFT"),
                ("down", "LSHIFT"), ("down", "L"), ("up", "L"), ("up", "LSHIFT"),
            ],
        )

        driver.events.clear()
        ctrl.handle_action({"action": "stop_cine"}, addr)
        self.assertEqual(
            driver.events,
            [
                ("release_all",),
                ("down", "LSHIFT"), ("down", "L"), ("up", "L"), ("up", "LSHIFT"),
            ],
        )

    def test_snapshot_is_lock_free_and_focus_outside_lock(self) -> None:
        driver = FakeDriver()
        lock_held_in_focus = []

        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: (
                lock_held_in_focus.append(ctrl._lock._is_owned()),
                FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            )[1],
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
        )
        ctrl.handle_input(
            {
                "seq": 1,
                "ts": 1,
                "keys": frozenset({"W"}),
                "gyro_dx": 0.0,
                "gyro_dy": 0.0,
                "gyro_on": False,
                "speed": "normal",
                "look_hold_rmb": True,
                "zoom_delta": 0,
            },
            ("127.0.0.1", 5006),
        )
        self.assertEqual(lock_held_in_focus, [False])
        self.assertTrue(ctrl.snapshot().connected)

    def test_calibrate_pitch_sweeps_up_down_center(self) -> None:
        driver = FakeDriver()
        focused = {"value": True}
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(focused["value"], "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
        )
        addr = ("127.0.0.1", 5006)
        st = ctrl.handle_action({"action": "calibrate_pitch"}, addr)
        self.assertEqual(st["message"], "Kalibrasi 90° selesai")
        # Starts with intentional double-tap Z to reset roll to 0, then sweeps pitch +-90 deg.
        self.assertEqual(driver.events[:4], [("down", "Z"), ("up", "Z"), ("down", "Z"), ("up", "Z")])
        self.assertEqual(driver.events[4], ("rmb_down",))
        self.assertEqual(driver.events[-1], ("rmb_up",))
        moves = [ev for ev in driver.events if ev[0] == "move"]
        self.assertEqual(len(moves), 120)
        self.assertEqual(sum(ev[2] for ev in moves[:30]), 30 * -35)
        self.assertEqual(sum(ev[2] for ev in moves[30:90]), 60 * 35)
        self.assertEqual(sum(ev[2] for ev in moves[90:]), 30 * -35)
        self.assertFalse(driver.rmb_held)

        driver.events.clear()
        focused["value"] = False
        ctrl.handle_action({"action": "calibrate_pitch"}, addr)
        self.assertEqual(driver.events, [])

    def test_roll_key_double_tap_guard_on_pc(self) -> None:
        driver = FakeDriver()
        now = {"t": 10.0}
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
            clock_fn=lambda: now["t"],
        )
        addr = ("127.0.0.1", 5006)
        base_pkt = {"ts": 1, "gyro_dx": 0.0, "gyro_dy": 0.0, "gyro_on": False, "speed": "normal", "look_hold_rmb": True, "zoom_delta": 0}
        ctrl.handle_input({**base_pkt, "seq": 1, "keys": frozenset({"Z"})}, addr)
        self.assertEqual(driver.held_keys, {"Z"})
        ctrl.handle_input({**base_pkt, "seq": 2, "keys": frozenset()}, addr)
        self.assertEqual(driver.held_keys, set())
        # Re-pressing Z inside 850ms guard window must be blocked.
        now["t"] += 0.3
        ctrl.handle_input({**base_pkt, "seq": 3, "keys": frozenset({"Z"})}, addr)
        self.assertEqual(driver.held_keys, set())
        # After 850ms pause, Z is allowed again.
        now["t"] += 0.7
        ctrl.handle_input({**base_pkt, "seq": 4, "keys": frozenset({"Z"})}, addr)
        self.assertEqual(driver.held_keys, {"Z"})


class MediaHubTests(unittest.TestCase):
    def test_serves_registered_photo_and_rejects_traversal(self) -> None:
        import tempfile
        import urllib.error
        import urllib.request

        with tempfile.TemporaryDirectory() as tmp:
            photo = Path(tmp) / "shot.png"
            png = capture.encode_png_rgb(1, 1, bytes([10, 20, 30]))
            photo.write_bytes(png)

            hub = MediaHub(host="127.0.0.1", port=0, video_dirs=[Path(tmp)])
            hub.start()
            try:
                item = hub.register("photo", photo)
                assert item is not None
                payload = hub.latest_payload("127.0.0.1")
                assert payload is not None
                with urllib.request.urlopen(payload["url"], timeout=2) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(resp.read(), png)

                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(f"http://127.0.0.1:{hub.port}/media/..%2Fshot.png", timeout=2)
                self.assertEqual(ctx.exception.code, 404)
            finally:
                hub.stop()

    def test_watch_new_video_registers_stable_mp4(self) -> None:
        import tempfile
        import threading
        import time

        with tempfile.TemporaryDirectory() as tmp:
            vid = Path(tmp) / "clip.mp4"
            started = time.time()
            vid.write_bytes(b"ftypmp42" + b"0" * 64)

            found: list[str] = []
            evt = threading.Event()
            hub = MediaHub(host="127.0.0.1", port=0, video_dirs=[Path(tmp)])
            hub.watch_new_video(
                started_at=started,
                on_found=lambda item: (found.append(item.name), evt.set()),
                timeout_sec=3.0,
                poll_sec=0.1,
            )
            self.assertTrue(evt.wait(timeout=2.5))
            self.assertEqual(found, ["clip.mp4"])


class PermissionsTests(unittest.TestCase):
    def test_firewall_rule_check_and_request_noop_non_windows(self) -> None:
        with patch.object(permissions.sys, "platform", "linux"):
            self.assertTrue(permissions.has_firewall_rule())
            self.assertTrue(permissions.request_firewall_permission())

    def test_firewall_rule_check_windows_subprocess(self) -> None:
        class _Res:
            def __init__(self, code: int) -> None:
                self.returncode = code

        with patch.object(permissions.sys, "platform", "win32"):
            with patch.object(permissions.subprocess, "run", return_value=_Res(0)):
                self.assertTrue(permissions.has_firewall_rule())
            with patch.object(permissions.subprocess, "run", return_value=_Res(1)):
                self.assertFalse(permissions.has_firewall_rule())

    def test_request_firewall_uses_detached_powershell(self) -> None:
        calls: list[list[str]] = []

        class _FakeProc:
            def wait(self, timeout: float = 0) -> int:
                return 0

            def kill(self) -> None:
                pass

        def _fake_popen(cmd, **_kwargs):
            calls.append(cmd)
            return _FakeProc()

        with patch.object(permissions.sys, "platform", "win32"):
            with patch.object(permissions, "has_firewall_rule", side_effect=[False, True]):
                with patch.object(permissions.subprocess, "Popen", side_effect=_fake_popen):
                    self.assertTrue(permissions.request_firewall_permission())
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], "powershell")
        self.assertIn("-Verb RunAs", calls[0][-1])


class V2StudioTests(unittest.TestCase):
    def test_qr_encoder_generates_valid_matrix(self) -> None:
        from freecam_receiver.qrcode_mini import encode_qr

        m = encode_qr("https://192.168.110.109:5443")
        n = len(m)
        self.assertGreaterEqual(n, 25)
        self.assertEqual(n, len(m[0]))
        # Verify top-left finder pattern corners and center are dark modules.
        self.assertTrue(m[0][0])
        self.assertTrue(m[0][6])
        self.assertTrue(m[6][0])
        self.assertTrue(m[3][3])
        self.assertFalse(m[1][1])

    def test_updater_version_comparison_and_sha256_verify(self) -> None:
        import hashlib
        import tempfile
        from freecam_receiver import updater

        self.assertTrue(updater.is_newer("2.0.0", "1.0.7"))
        self.assertTrue(updater.is_newer("2.0.1", "2.0.0"))
        self.assertFalse(updater.is_newer("2.0.0", "2.0.0"))
        self.assertFalse(updater.is_newer("1.9.9", "2.0.0"))

        payload = b"fake-installer-bytes"
        good_sha = hashlib.sha256(payload).hexdigest()

        class _FakeResp:
            status = 200
            headers = {"Content-Length": str(len(payload))}

            def __init__(self, data: bytes) -> None:
                self._data = data
                self._pos = 0

            def read(self, n: int = -1) -> bytes:
                if self._pos >= len(self._data):
                    return b""
                if n is None or n < 0:
                    chunk = self._data[self._pos :]
                else:
                    chunk = self._data[self._pos : self._pos + n]
                self._pos += len(chunk)
                return chunk

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        manifest = json.dumps(
            {
                "version": "2.1.0",
                "pc": {
                    "available": True,
                    "url": "/downloads/cdid-freecam-setup.exe",
                    "sha256": good_sha,
                    "sizeBytes": len(payload),
                },
            }
        ).encode("utf-8")

        with patch.object(updater.urllib.request, "urlopen", return_value=_FakeResp(manifest)):
            info = updater.check_for_update("2.0.0")
        assert info is not None
        self.assertEqual(info.version, "2.1.0")
        self.assertEqual(info.url, "https://cdid-leak.pages.dev/downloads/cdid-freecam-setup.exe")

        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(updater.urllib.request, "urlopen", return_value=_FakeResp(payload)):
                out = updater.download_update(info, dest_dir=Path(tmp))
                self.assertEqual(out.read_bytes(), payload)

            bad = updater.UpdateInfo(version="2.1.0", url=info.url, sha256="0" * 64, size_bytes=len(payload))
            with patch.object(updater.urllib.request, "urlopen", return_value=_FakeResp(payload)):
                with self.assertRaises(ValueError):
                    updater.download_update(bad, dest_dir=Path(tmp))

    def test_tls_cert_generation_for_lan_ip(self) -> None:
        import tempfile
        from freecam_receiver.tls_cert import ensure_lan_certificate

        with tempfile.TemporaryDirectory() as tmp:
            pair = ensure_lan_certificate("192.168.110.109", cert_dir=Path(tmp))
            assert pair is not None
            cert_path, key_path = pair
            self.assertTrue(cert_path.is_file())
            self.assertTrue(key_path.is_file())
            self.assertIn(b"BEGIN CERTIFICATE", cert_path.read_bytes())
            # Second call should reuse cached certificate.
            pair2 = ensure_lan_certificate("192.168.110.109", cert_dir=Path(tmp))
            self.assertEqual(pair, pair2)

    def test_web_server_serves_ui_info_and_websocket_roundtrip(self) -> None:
        import base64
        import struct
        import urllib.request
        from freecam_receiver.web_server import WebControllerServer

        driver = FakeDriver()
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
        )
        hub = MediaHub(host="127.0.0.1", port=0, video_dirs=[])
        ws_srv = WebControllerServer(
            controller=ctrl,
            media_hub=hub,
            local_ip_provider=lambda: "127.0.0.1",
            host="127.0.0.1",
            http_port=0,
            https_port=0,
            enable_https=False,
        )
        ws_srv.start()
        try:
            ctrl.tick_watchdog()
            with urllib.request.urlopen(f"http://127.0.0.1:{ws_srv.http_port}/", timeout=2) as resp:
                self.assertEqual(resp.status, 200)
                html = resp.read().decode("utf-8")
                self.assertIn("CDID Freecam", html)
                self.assertNotIn("<style", html.lower())

            with urllib.request.urlopen(f"http://127.0.0.1:{ws_srv.http_port}/api/info", timeout=2) as resp:
                info = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(info["ip"], "127.0.0.1")
                self.assertTrue(info["roblox_focused"])

            # RFC 6455 WebSocket handshake + masked ping frame roundtrip.
            sock = socket.create_connection(("127.0.0.1", ws_srv.http_port), timeout=2)
            try:
                key = base64.b64encode(b"0123456789abcdef").decode("ascii")
                req = (
                    f"GET /ws HTTP/1.1\r\n"
                    f"Host: 127.0.0.1:{ws_srv.http_port}\r\n"
                    "Upgrade: websocket\r\n"
                    "Connection: Upgrade\r\n"
                    f"Sec-WebSocket-Key: {key}\r\n"
                    "Sec-WebSocket-Version: 13\r\n\r\n"
                ).encode("ascii")
                sock.sendall(req)
                handshake = sock.recv(1024)
                self.assertIn(b"101 Switching Protocols", handshake)

                msg = json.dumps({"v": 1, "type": "ping", "ts": 987654}).encode("utf-8")
                mask = b"\x01\x02\x03\x04"
                masked = bytes(msg[i] ^ mask[i & 3] for i in range(len(msg)))
                frame = bytes((0x81, 0x80 | len(msg))) + mask + masked
                sock.sendall(frame)

                hdr = sock.recv(2)
                self.assertEqual(hdr[0], 0x81)
                length = hdr[1] & 0x7F
                if length == 126:
                    length = struct.unpack("!H", sock.recv(2))[0]
                body = b""
                while len(body) < length:
                    body += sock.recv(length - len(body))
                pong = json.loads(body.decode("utf-8"))
                self.assertEqual(pong["type"], "status")
                self.assertEqual(pong["ping_ts"], 987654)
            finally:
                sock.close()
        finally:
            ws_srv.stop()

    def test_gyro_speed_decoupled_from_slow_movement(self) -> None:
        driver = FakeDriver()
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
        )
        ctrl.handle_input(
            {
                "seq": 1,
                "ts": 1,
                "keys": frozenset({"W"}),
                "gyro_dx": 10.0,
                "gyro_dy": -5.0,
                "gyro_on": True,
                "speed": "slow",
                "look_hold_rmb": True,
                "zoom_delta": 0,
            },
            ("127.0.0.1", 5006),
        )
        self.assertIn("LSHIFT", driver.held_keys)
        moves = [ev for ev in driver.events if ev[0] == "move"]
        self.assertEqual(moves, [("move", 10, -5)])

    def test_gdiplus_jpeg_encoder_produces_valid_jpeg(self) -> None:
        if sys.platform != "win32":
            self.skipTest("Win32 GDI+ only")
        import ctypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
        screen_dc = user32.GetDC(0)
        self.assertTrue(screen_dc)
        bmp = gdi32.CreateCompatibleBitmap(screen_dc, 16, 16)
        try:
            self.assertTrue(bmp)
            jpeg = capture._encode_hbitmap_jpeg_gdiplus(int(bmp), quality=62)
            assert jpeg is not None
            self.assertTrue(jpeg.startswith(b"\xff\xd8\xff"))
            self.assertTrue(jpeg.endswith(b"\xff\xd9"))
        finally:
            if bmp:
                gdi32.DeleteObject(bmp)
            user32.ReleaseDC(0, screen_dc)

    def test_web_server_ws_stream_sends_binary_frame(self) -> None:
        import base64
        import struct
        from freecam_receiver.web_server import WebControllerServer

        fake_jpeg = b"\xff\xd8\xff\xe0TEST_JPEG\xff\xd9"
        driver = FakeDriver()
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
        )
        hub = MediaHub(host="127.0.0.1", port=0, video_dirs=[])
        ws_srv = WebControllerServer(
            controller=ctrl,
            media_hub=hub,
            local_ip_provider=lambda: "127.0.0.1",
            host="127.0.0.1",
            http_port=0,
            https_port=0,
            enable_https=False,
        )
        ws_srv.start()
        try:
            with patch.object(hub, "_get_preview_frame", return_value=(fake_jpeg, "image/jpeg")):
                sock = socket.create_connection(("127.0.0.1", ws_srv.http_port), timeout=2)
                try:
                    key = base64.b64encode(b"abcdef0123456789").decode("ascii")
                    req = (
                        f"GET /ws-stream HTTP/1.1\r\n"
                        f"Host: 127.0.0.1:{ws_srv.http_port}\r\n"
                        "Upgrade: websocket\r\n"
                        "Connection: Upgrade\r\n"
                        f"Sec-WebSocket-Key: {key}\r\n"
                        "Sec-WebSocket-Version: 13\r\n\r\n"
                    ).encode("ascii")
                    sock.sendall(req)
                    handshake = sock.recv(1024)
                    self.assertIn(b"101 Switching Protocols", handshake)

                    msg = b"n"
                    mask = b"\x05\x06\x07\x08"
                    masked = bytes(msg[i] ^ mask[i & 3] for i in range(len(msg)))
                    sock.sendall(bytes((0x81, 0x80 | len(msg))) + mask + masked)

                    hdr = sock.recv(2)
                    self.assertEqual(hdr[0], 0x82)
                    length = hdr[1] & 0x7F
                    if length == 126:
                        length = struct.unpack("!H", sock.recv(2))[0]
                    body = b""
                    while len(body) < length:
                        body += sock.recv(length - len(body))
                    self.assertEqual(body, fake_jpeg)
                finally:
                    sock.close()
        finally:
            ws_srv.stop()

    def test_cross_platform_roblox_window_matching(self) -> None:
        self.assertTrue(is_roblox_window("Roblox", "RobloxPlayer"))
        self.assertTrue(is_roblox_window("Place1", "RobloxStudio"))
        self.assertTrue(is_roblox_window("Roblox", "sober"))
        self.assertTrue(is_roblox_window("Roblox", "org.vinegarhq.sober"))
        self.assertTrue(is_roblox_window("Roblox - CDID", "wine64-preloader"))
        self.assertFalse(is_roblox_window("Roblox - Safari", "Safari"))
        self.assertFalse(is_roblox_window("Roblox Wiki", "firefox"))
        self.assertFalse(is_roblox_window("Roblox - Chrome", "chrome"))

    def test_create_input_driver_selects_platform(self) -> None:
        from freecam_receiver import win32_input

        with patch.object(win32_input.sys, "platform", "win32"):
            self.assertIsInstance(win32_input.create_input_driver(), win32_input.Win32SendInputDriver)
        with patch.object(win32_input.sys, "platform", "darwin"):
            self.assertIsInstance(win32_input.create_input_driver(), win32_input.MacOSQuartzInputDriver)
        with patch.object(win32_input.sys, "platform", "linux"):
            self.assertIsInstance(win32_input.create_input_driver(), win32_input.LinuxInputDriver)

    def test_updater_resolves_per_platform_manifest(self) -> None:
        from freecam_receiver import updater

        manifest = json.dumps(
            {
                "version": "2.3.0",
                "pc": {"available": True, "url": "/downloads/cdid-freecam-setup.exe", "sha256": "a" * 64, "sizeBytes": 100},
                "platforms": {
                    "macos": {"available": True, "url": "/downloads/cdid-freecam-macos.zip", "sha256": "b" * 64, "sizeBytes": 200},
                    "linux": {"available": True, "url": "/downloads/cdid-freecam-linux.tar.gz", "sha256": "c" * 64, "sizeBytes": 300},
                },
            }
        ).encode("utf-8")

        class _Resp:
            status = 200
            def read(self):
                return manifest
            def __enter__(self):
                return self
            def __exit__(self, *_a):
                return False

        with patch.object(updater.urllib.request, "urlopen", return_value=_Resp()):
            with patch.object(updater.sys, "platform", "darwin"):
                mac = updater.check_for_update("2.2.0")
            assert mac is not None
            self.assertTrue(mac.url.endswith("cdid-freecam-macos.zip"))

        with patch.object(updater.urllib.request, "urlopen", return_value=_Resp()):
            with patch.object(updater.sys, "platform", "linux"):
                lin = updater.check_for_update("2.2.0")
            assert lin is not None
            self.assertTrue(lin.url.endswith("cdid-freecam-linux.tar.gz"))

        with patch.object(updater.urllib.request, "urlopen", return_value=_Resp()):
            with patch.object(updater.sys, "platform", "win32"):
                win = updater.check_for_update("2.2.0")
            assert win is not None
            self.assertTrue(win.url.endswith("cdid-freecam-setup.exe"))

    def test_unix_packages_have_lf_and_exec_bits(self) -> None:
        import importlib.util
        import tarfile
        import zipfile

        pkg_script = ROOT.parents[1] / "scripts" / "package-unix-freecam.py"
        spec = importlib.util.spec_from_file_location("pkg_unix", pkg_script)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mac_zip, linux_tar = mod.build_packages()

        with zipfile.ZipFile(mac_zip, "r") as zf:
            names = zf.namelist()
            for target in (
                "CDID-Freecam-macOS/Start CDID Freecam.command",
                "CDID-Freecam-macOS/install-macos.sh",
            ):
                self.assertIn(target, names)
                info = zf.getinfo(target)
                mode = (info.external_attr >> 16) & 0o777
                self.assertEqual(mode, 0o755)
                self.assertNotIn(b"\r\n", zf.read(target))

        with tarfile.open(linux_tar, "r:gz") as tf:
            for target in (
                "cdid-freecam-linux/start-cdid-freecam.sh",
                "cdid-freecam-linux/install-linux.sh",
            ):
                member = tf.getmember(target)
                self.assertEqual(member.mode & 0o777, 0o755)
                fh = tf.extractfile(member)
                assert fh is not None
                self.assertNotIn(b"\r\n", fh.read())

    def test_controller_enforces_access_code_and_single_session(self) -> None:
        driver = FakeDriver()
        now = {"t": 10.0}
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
            clock_fn=lambda: now["t"],
            access_code="ABC123",
        )
        addr1 = ("192.168.1.10", 5006)
        addr2 = ("192.168.1.20", 5006)

        bad = ctrl.handle_hello({"client_id": "phone-1", "code": "WRONG"}, addr1)
        self.assertEqual(bad.get("rejected"), "invalid_code")
        self.assertFalse(bad["connected"])

        missing = ctrl.handle_hello({"client_id": "phone-1"}, addr1)
        self.assertEqual(missing.get("rejected"), "invalid_code")

        ok1 = ctrl.handle_hello({"client_id": "phone-1", "code": "abc123"}, addr1)
        self.assertTrue(ok1["connected"])
        self.assertIsNone(ok1.get("rejected"))

        ctrl.handle_input(
            {
                "seq": 1,
                "ts": 1,
                "code": "ABC123",
                "keys": frozenset({"W"}),
                "gyro_dx": 0.0,
                "gyro_dy": 0.0,
                "gyro_on": False,
                "speed": "normal",
                "look_hold_rmb": True,
                "zoom_delta": 0,
            },
            addr1,
        )
        self.assertEqual(driver.held_keys, {"W"})

        # Second device with valid code must be rejected without touching active session.
        full = ctrl.handle_hello({"client_id": "phone-2", "code": "ABC123"}, addr2)
        self.assertEqual(full.get("rejected"), "session_full")
        self.assertEqual(driver.held_keys, {"W"})

        full_input = ctrl.handle_input(
            {
                "seq": 1,
                "ts": 2,
                "code": "ABC123",
                "keys": frozenset({"S"}),
                "gyro_dx": 0.0,
                "gyro_dy": 0.0,
                "gyro_on": False,
                "speed": "normal",
                "look_hold_rmb": True,
                "zoom_delta": 0,
            },
            addr2,
        )
        assert full_input is not None
        self.assertEqual(full_input.get("rejected"), "session_full")
        self.assertEqual(driver.held_keys, {"W"})

        # After active session disconnects, second device can join.
        ctrl.handle_bye(addr1)
        self.assertEqual(driver.held_keys, set())
        ok2 = ctrl.handle_hello({"client_id": "phone-2", "code": "ABC123"}, addr2)
        self.assertTrue(ok2["connected"])

        # Rotating access code invalidates old code and drops active session.
        new_code = ctrl.rotate_access_code()
        self.assertNotEqual(new_code, "ABC123")
        self.assertFalse(ctrl.snapshot().connected)
        rejected_old = ctrl.handle_hello({"client_id": "phone-2", "code": "ABC123"}, addr2)
        self.assertEqual(rejected_old.get("rejected"), "invalid_code")

    def test_web_server_enforces_access_code_and_max_one_session(self) -> None:
        import base64
        import urllib.error
        import urllib.request
        from freecam_receiver.web_server import WebControllerServer

        driver = FakeDriver()
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
            access_code="SAFE99",
        )
        hub = MediaHub(host="127.0.0.1", port=0, video_dirs=[])
        ws_srv = WebControllerServer(
            controller=ctrl,
            media_hub=hub,
            local_ip_provider=lambda: "127.0.0.1",
            host="127.0.0.1",
            http_port=0,
            https_port=0,
            enable_https=False,
        )
        ws_srv.start()

        def _ws_upgrade(path: str):
            s = socket.create_connection(("127.0.0.1", ws_srv.http_port), timeout=2)
            key = base64.b64encode(b"1234567890abcdef").decode("ascii")
            req = (
                f"GET {path} HTTP/1.1\r\n"
                f"Host: 127.0.0.1:{ws_srv.http_port}\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {key}\r\n"
                "Sec-WebSocket-Version: 13\r\n\r\n"
            ).encode("ascii")
            s.sendall(req)
            resp = s.recv(1024)
            return s, resp

        try:
            self.assertIn("?code=SAFE99", ws_srv.access_url())

            with urllib.request.urlopen(f"http://127.0.0.1:{ws_srv.http_port}/api/info", timeout=2) as r:
                info = json.loads(r.read().decode("utf-8"))
                self.assertTrue(info["requires_code"])
                self.assertFalse(info["code_valid"])
                self.assertFalse(info["session_busy"])

            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"http://127.0.0.1:{ws_srv.http_port}/frame.jpg", timeout=2)
            self.assertEqual(ctx.exception.code, 403)

            s_bad, r_bad = _ws_upgrade("/ws?client_id=p1")
            s_bad.close()
            self.assertIn(b"401 Unauthorized", r_bad)

            s1, r1 = _ws_upgrade("/ws?code=SAFE99&client_id=p1")
            try:
                self.assertIn(b"101 Switching Protocols", r1)

                # Second concurrent /ws must be rejected with 409 Conflict.
                s2, r2 = _ws_upgrade("/ws?code=SAFE99&client_id=p2")
                s2.close()
                self.assertIn(b"409 Conflict", r2)

                # Different client_id on /ws-stream must also be rejected with 409.
                st_bad, rst_bad = _ws_upgrade("/ws-stream?code=SAFE99&client_id=p2")
                st_bad.close()
                self.assertIn(b"409 Conflict", rst_bad)

                # Same client_id on /ws-stream is allowed.
                st_ok, rst_ok = _ws_upgrade("/ws-stream?code=SAFE99&client_id=p1")
                try:
                    self.assertIn(b"101 Switching Protocols", rst_ok)
                finally:
                    st_ok.close()
            finally:
                s1.close()

            # Allow thread cleanup, then verify a new client can connect.
            import time
            time.sleep(0.35)
            s3, r3 = _ws_upgrade("/ws?code=SAFE99&client_id=p2")
            try:
                self.assertIn(b"101 Switching Protocols", r3)
            finally:
                s3.close()
        finally:
            ws_srv.stop()

    def test_classify_roblox_ui_rgb_states(self) -> None:
        w, h = 320, 188

        def _make_buf(r: int, g: int, b: int) -> bytearray:
            return bytearray([r, g, b] * (w * h))

        def _fill_rect(buf: bytearray, x0: int, y0: int, x1: int, y1: int, r: int, g: int, b: int) -> None:
            for y in range(max(0, y0), min(h, y1)):
                for x in range(max(0, x0), min(w, x1)):
                    i = (y * w + x) * 3
                    buf[i] = r
                    buf[i + 1] = g
                    buf[i + 2] = b

        # 1. Pure black and pure white -> freecam_on (no false positives).
        self.assertEqual(capture.classify_roblox_ui_rgb(w, h, bytes(_make_buf(0, 0, 0))), "freecam_on")
        self.assertEqual(capture.classify_roblox_ui_rgb(w, h, bytes(_make_buf(255, 255, 255))), "freecam_on")

        # 2. Menu open: dark left sidebar + blue Leave/Keluar bar.
        menu_buf = _make_buf(90, 90, 90)
        _fill_rect(menu_buf, int(0.01 * w), int(0.20 * h), int(0.23 * w), int(0.95 * h), 20, 20, 24)
        _fill_rect(menu_buf, int(0.02 * w), int(0.84 * h), int(0.22 * w), int(0.91 * h), 40, 70, 175)
        self.assertEqual(capture.classify_roblox_ui_rgb(w, h, bytes(menu_buf)), "menu_open")

        # 3. Freecam off: dark money box with bright white border & text + left icon strip.
        off_buf = _make_buf(80, 80, 80)
        _fill_rect(off_buf, int(0.01 * w), int(0.67 * h), int(0.18 * w), int(0.74 * h), 18, 18, 22)
        _fill_rect(off_buf, int(0.01 * w), int(0.67 * h), int(0.18 * w), int(0.67 * h) + 2, 235, 235, 235)
        _fill_rect(off_buf, int(0.02 * w), int(0.695 * h), int(0.12 * w), int(0.725 * h), 235, 235, 235)
        self.assertEqual(capture.classify_roblox_ui_rgb(w, h, bytes(off_buf)), "freecam_off")

    def test_controller_auto_handles_menu_and_freecam_state(self) -> None:
        driver = FakeDriver()
        now = {"t": 10.0}
        ui_seq = {"state": "menu_open"}

        def _detect() -> str:
            st = ui_seq["state"]
            if st == "menu_open":
                ui_seq["state"] = "freecam_off"
            return st

        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
            clock_fn=lambda: now["t"],
            ui_state_detector=_detect,
        )
        addr = ("127.0.0.1", 5006)
        # start_cine sees menu_open -> ESC -> re-detects freecam_off -> Shift+L.
        with patch("freecam_receiver.window_focus.focus_roblox_window", return_value=True):
            st = ctrl.handle_action({"action": "start_cine"}, addr)
        self.assertEqual(st["ui_state"], "freecam_on")
        self.assertEqual(
            driver.events,
            [("down", "ESC"), ("up", "ESC"), ("down", "LSHIFT"), ("down", "L"), ("up", "L"), ("up", "LSHIFT")],
        )

        # start_cine when already freecam_on must NOT send Shift+L.
        driver.events.clear()
        ui_seq["state"] = "freecam_on"
        with patch("freecam_receiver.window_focus.focus_roblox_window", return_value=True):
            ctrl.handle_action({"action": "start_cine"}, addr)
        self.assertEqual(driver.events, [])

        # Watchdog sees freecam_off while connected & cine active -> sends Shift+L.
        now["t"] += 2.0
        ui_seq["state"] = "freecam_off"
        ctrl._last_packet_at = now["t"]
        ctrl.tick_watchdog()
        self.assertEqual(driver.events, [("down", "LSHIFT"), ("down", "L"), ("up", "L"), ("up", "LSHIFT")])

        # stop_cine when already freecam_off must NOT send Shift+L.
        driver.events.clear()
        ui_seq["state"] = "freecam_off"
        ctrl.handle_action({"action": "stop_cine"}, addr)
        self.assertEqual(driver.events, [("release_all",)])

    def test_topmost_enabled_during_cine_and_restored_on_stop_and_disconnect(self) -> None:
        driver = FakeDriver()
        topmost_calls: list[bool] = []
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
            topmost_setter=lambda enabled: (topmost_calls.append(enabled) or True),
        )
        addr = ("127.0.0.1", 5006)
        with patch("freecam_receiver.window_focus.focus_roblox_window", return_value=True):
            ctrl.handle_action({"action": "start_cine"}, addr)
        self.assertEqual(topmost_calls, [True])

        ctrl.handle_action({"action": "stop_cine"}, addr)
        self.assertEqual(topmost_calls, [True, False])

        with patch("freecam_receiver.window_focus.focus_roblox_window", return_value=True):
            ctrl.handle_action({"action": "start_cine"}, addr)
        self.assertEqual(topmost_calls, [True, False, True])

        ctrl.handle_bye(addr)
        self.assertEqual(topmost_calls, [True, False, True, False])

    def test_roll_allows_instant_z_to_c_switch_while_blocking_same_key_double_tap(self) -> None:
        driver = FakeDriver()
        now = {"t": 10.0}
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
            clock_fn=lambda: now["t"],
        )
        addr = ("127.0.0.1", 5006)
        base_pkt = {
            "ts": 1,
            "gyro_dx": 0.0,
            "gyro_dy": 0.0,
            "gyro_on": False,
            "speed": "normal",
            "look_hold_rmb": True,
            "zoom_delta": 0,
        }
        # Press Z -> immediately switch to C (allowed with 0ms delay).
        ctrl.handle_input({**base_pkt, "seq": 1, "keys": frozenset({"Z"})}, addr)
        self.assertEqual(driver.held_keys, {"Z"})
        now["t"] += 0.05
        ctrl.handle_input({**base_pkt, "seq": 2, "keys": frozenset({"C"})}, addr)
        self.assertEqual(driver.held_keys, {"C"})
        # Switch straight back to Z within 550ms -> Z is blocked (same-key double-tap guard).
        now["t"] += 0.1
        ctrl.handle_input({**base_pkt, "seq": 3, "keys": frozenset({"Z"})}, addr)
        self.assertEqual(driver.held_keys, set())
        # After 550ms from Z's release, Z is allowed again.
        now["t"] += 0.5
        ctrl.handle_input({**base_pkt, "seq": 4, "keys": frozenset({"Z"})}, addr)
        self.assertEqual(driver.held_keys, {"Z"})

    def test_camera_rotation_tracker_detects_roll_and_optical_flow(self) -> None:
        import math
        from freecam_receiver.rotation_tracker import CameraRotationTracker

        tracker = CameraRotationTracker()
        w, h = 96, 64

        def _horizon_frame(tilt_deg: float, shift_x: float = 0.0, shift_y: float = 0.0) -> bytes:
            # Tilted horizon + vertical stripe pattern so roll & 1D flow are both clear.
            rad = math.radians(-tilt_deg)
            ca, sa = math.cos(rad), math.sin(rad)
            cx, cy = w / 2.0, h / 2.0
            buf = bytearray(w * h * 3)
            for y in range(h):
                for x in range(w):
                    u = (x - cx - shift_x) * ca + (y - cy - shift_y) * sa
                    v = -(x - cx - shift_x) * sa + (y - cy - shift_y) * ca
                    lum = 210 if v < 0 else 45
                    if abs(u) < 4 or abs(u - 22) < 3 or abs(u + 22) < 3:
                        lum = 128 if v < 0 else 180
                    i = (y * w + x) * 3
                    buf[i] = lum
                    buf[i + 1] = lum
                    buf[i + 2] = lum
            return bytes(buf)

        # 1. Visual roll detection on a +15 deg clockwise roll frame.
        frame_tilted = _horizon_frame(15.0)
        est_roll, conf = tracker.detect_roll_from_rgb(w, h, frame_tilted)
        self.assertGreater(conf, 0.4)
        self.assertAlmostEqual(est_roll, 15.0, delta=3.0)

        # 2. 1D optical flow detects horizontal shift -> yaw change.
        t2 = CameraRotationTracker()
        f1 = _horizon_frame(0.0, shift_x=0.0, shift_y=0.0)
        f2 = _horizon_frame(0.0, shift_x=-4.0, shift_y=0.0)
        t2.analyze_rgb_frame(w, h, f1, 0.0)
        rot = t2.analyze_rgb_frame(w, h, f2, 0.2)
        self.assertGreater(rot["yaw"], 0.5)
        self.assertGreaterEqual(rot["conf"], 0.35)

    def test_visual_target_tracker_locks_and_tracks_moving_subject(self) -> None:
        from freecam_receiver.target_tracker import VisualTargetTracker

        w, h = 96, 64

        def _make_scene(cx: int, cy: int) -> bytes:
            buf = bytearray([25, 28, 34] * (w * h))
            for y in range(max(0, cy - 6), min(h, cy + 7)):
                for x in range(max(0, cx - 8), min(w, cx + 9)):
                    i = (y * w + x) * 3
                    buf[i] = 240
                    buf[i + 1] = 190
                    buf[i + 2] = 60
            return bytes(buf)

        tracker = VisualTargetTracker()
        f0 = _make_scene(w // 2, h // 2)
        self.assertTrue(tracker.lock_on_rgb(w, h, f0, 0.5, 0.5))

        f1 = _make_scene(w // 2 + 10, h // 2 + 6)
        err_x, err_y, conf, active = tracker.update_rgb(w, h, f1)
        self.assertTrue(active)
        self.assertGreater(conf, 0.5)
        self.assertGreater(err_x, 0.03)
        self.assertGreater(err_y, 0.03)

        # Controller integration: lock_target + shifted frame emits positive dx/dy.
        driver = FakeDriver()
        now = {"t": 10.0}
        scene = {"frame": f0}
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
            clock_fn=lambda: now["t"],
            frame_capturer=lambda: (w, h, scene["frame"]),
        )
        addr = ("127.0.0.1", 5006)
        with patch("freecam_receiver.window_focus.focus_roblox_window", return_value=True):
            ctrl.handle_action({"action": "start_cine"}, addr)
        st = ctrl.handle_action({"action": "lock_target", "tx": 0.5, "ty": 0.5}, addr)
        self.assertTrue(st["target"]["locked"])

        scene["frame"] = f1
        now["t"] += 0.1
        ctrl._last_packet_at = now["t"]
        ctrl.tick_watchdog()
        moves = [(e[1], e[2]) for e in driver.events if e[0] == "move"]
        self.assertTrue(moves)
        last_dx, last_dy = moves[-1]
        self.assertGreater(last_dx, 0)
        self.assertGreater(last_dy, 0)

    def test_protected_build_hides_source_and_imports_cleanly(self) -> None:
        import importlib.util
        import os
        import subprocess
        import sys
        import tarfile
        import tempfile
        import zipfile

        protect_script = ROOT.parents[1] / "scripts" / "protect-freecam.py"
        spec = importlib.util.spec_from_file_location("protect_freecam_test", protect_script)
        assert spec and spec.loader
        protect_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(protect_mod)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "staged"
            protect_mod.build_protected_staging(out_dir)

            pkg_out = out_dir / "freecam_receiver"
            vault = pkg_out / "_core.bin"
            self.assertTrue(vault.is_file())
            self.assertFalse((pkg_out / "controller.py").exists())
            self.assertFalse((pkg_out / "app.py").exists())
            self.assertFalse((pkg_out / "target_tracker.py").exists())
            self.assertNotIn(b"CameraRotationTracker", vault.read_bytes())

            env = dict(os.environ)
            env["PYTHONPATH"] = str(out_dir)
            proc = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    (
                        "import freecam_receiver, freecam_receiver.controller, "
                        "freecam_receiver.target_tracker, freecam_receiver.rotation_tracker, "
                        "freecam_receiver.overlay, freecam_receiver.protocol; "
                        "assert freecam_receiver.__version__; "
                        "assert hasattr(freecam_receiver.target_tracker, 'VisualTargetTracker'); "
                        "print('PROTECTED_IMPORT_OK')"
                    ),
                ],
                env=env,
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr or proc.stdout)
            self.assertIn("PROTECTED_IMPORT_OK", proc.stdout)

        # Verify Unix bundles contain _core.bin and zero plaintext freecam_receiver/*.py modules.
        pkg_script = ROOT.parents[1] / "scripts" / "package-unix-freecam.py"
        spec_u = importlib.util.spec_from_file_location("pkg_unix_prot", pkg_script)
        assert spec_u and spec_u.loader
        mod_u = importlib.util.module_from_spec(spec_u)
        spec_u.loader.exec_module(mod_u)
        mac_zip, linux_tar = mod_u.build_packages()

        with zipfile.ZipFile(mac_zip, "r") as zf:
            names = zf.namelist()
            self.assertIn("CDID-Freecam-macOS/freecam_receiver/_core.bin", names)
            self.assertNotIn("CDID-Freecam-macOS/freecam_receiver/controller.py", names)
        with tarfile.open(linux_tar, "r:gz") as tf:
            names = tf.getnames()
            self.assertIn("cdid-freecam-linux/freecam_receiver/_core.bin", names)
            self.assertNotIn("cdid-freecam-linux/freecam_receiver/controller.py", names)

    def test_cursor_centered_before_rmb_hold(self) -> None:
        driver = FakeDriver()
        events: list[str] = []

        orig_rmb_down = driver.mouse_right_down

        def _tracked_rmb_down() -> None:
            events.append("rmb_down")
            orig_rmb_down()

        driver.mouse_right_down = _tracked_rmb_down  # type: ignore[method-assign]
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
            cursor_centerer=lambda: (events.append("center") or True),
        )
        addr = ("127.0.0.1", 5006)
        ctrl.handle_input(
            {
                "seq": 1,
                "ts": 1,
                "keys": frozenset(),
                "gyro_dx": 1.0,
                "gyro_dy": 0.0,
                "gyro_on": True,
                "speed": "normal",
                "look_hold_rmb": True,
                "zoom_delta": 0,
            },
            addr,
        )
        self.assertEqual(events, ["center", "rmb_down"])

    def test_stop_cine_retries_shift_l_until_freecam_off(self) -> None:
        driver = FakeDriver()
        states = iter(["freecam_on", "freecam_on", "freecam_off"])
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
            ui_state_detector=lambda: next(states, "freecam_off"),
        )
        addr = ("127.0.0.1", 5006)
        ctrl._cine_active = True
        ctrl.handle_action({"action": "stop_cine"}, addr)
        # Must press Shift+L twice until detector reports freecam_off.
        l_downs = [e for e in driver.events if e == ("down", "L")]
        self.assertEqual(len(l_downs), 2)
        self.assertFalse(ctrl.snapshot().cine_active)

    def test_visual_target_tracker_survives_lighting_shift_and_occlusion(self) -> None:
        from freecam_receiver.target_tracker import VisualTargetTracker

        w, h = 96, 64

        def _make_scene(cx: int, cy: int, delta_luma: int = 0) -> bytes:
            def _c(v: int) -> int:
                return max(0, min(255, v + delta_luma))

            bg = (_c(55), _c(58), _c(64))
            buf = bytearray(bg * (w * h))
            for y in range(max(0, cy - 6), min(h, cy + 7)):
                for x in range(max(0, cx - 8), min(w, cx + 9)):
                    i = (y * w + x) * 3
                    buf[i] = _c(215)
                    buf[i + 1] = _c(165)
                    buf[i + 2] = _c(65)
            return bytes(buf)

        tracker = VisualTargetTracker()
        f0 = _make_scene(w // 2, h // 2, delta_luma=0)
        self.assertTrue(tracker.lock_on_rgb(w, h, f0, 0.5, 0.5))

        # 1. Shadow (-45 brightness) and bright light (+35 brightness) stay locked and track accurately.
        f_dark = _make_scene(w // 2 + 8, h // 2, delta_luma=-45)
        err_x, _err_y, conf_d, active_d = tracker.update_rgb(w, h, f_dark)
        self.assertTrue(active_d)
        self.assertGreater(conf_d, 0.55)
        self.assertGreater(err_x, 0.03)

        f_bright = _make_scene(w // 2 + 12, h // 2, delta_luma=35)
        _err_x2, _err_y2, conf_b, active_b = tracker.update_rgb(w, h, f_bright)
        self.assertTrue(active_b)
        self.assertGreater(conf_b, 0.55)

        # 2. Survives 10 frames of full occlusion without unlocking, then re-acquires shifted subject.
        occluded = bytes([18, 18, 20] * (w * h))
        for _ in range(10):
            _ex, _ey, _c, active_o = tracker.update_rgb(w, h, occluded)
            self.assertTrue(active_o)
            self.assertTrue(tracker.locked)

        f_reappear = _make_scene(w // 2 + 26, h // 2 + 2, delta_luma=0)
        err_xr, _err_yr, conf_r, active_r = tracker.update_rgb(w, h, f_reappear)
        self.assertTrue(active_r)
        self.assertGreater(conf_r, 0.5)
        self.assertGreater(err_xr, 0.10)

    def test_visual_target_tracker_drone_scale_velocity_and_background_rejection(self) -> None:
        from freecam_receiver.target_tracker import VisualTargetTracker

        w, h = 120, 80

        def _make_rect(cx: int, cy: int, rw: int, rh: int, fg=(220, 170, 50), bg=(45, 52, 65)) -> bytes:
            buf = bytearray(bg * (w * h))
            for y in range(max(0, cy - rh), min(h, cy + rh + 1)):
                for x in range(max(0, cx - rw), min(w, cx + rw + 1)):
                    i = (y * w + x) * 3
                    buf[i] = fg[0]
                    buf[i + 1] = fg[1]
                    buf[i + 2] = fg[2]
            return bytes(buf)

        tracker = VisualTargetTracker()
        f0 = _make_rect(w // 2, h // 2, 8, 9)
        self.assertTrue(tracker.lock_on_rgb(w, h, f0, 0.5, 0.5))
        snap0 = tracker.snapshot()
        self.assertEqual(snap0["state"], "locked")
        self.assertGreaterEqual(snap0["w"], 0.08)
        self.assertLessEqual(snap0["w"], 0.42)

        # Move subject steadily right to build positive velocity.
        for step in (6, 12, 18):
            f_mv = _make_rect(w // 2 + step, h // 2, 8, 9)
            _ex, _ey, conf, active = tracker.update_rgb(w, h, f_mv)
            self.assertTrue(active)
            self.assertGreater(conf, 0.55)
        self.assertGreater(tracker.vx, 0.005)
        self.assertEqual(tracker.state, "locked")

        # Brief occlusion enters coasting before searching.
        blank = bytes([20, 22, 26] * (w * h))
        tracker.update_rgb(w, h, blank)
        self.assertEqual(tracker.state, "coasting")
        self.assertTrue(tracker.locked)
        for _ in range(12):
            tracker.update_rgb(w, h, blank)
        self.assertEqual(tracker.state, "searching")
        self.assertTrue(tracker.locked)

    def test_controller_drone_gimbal_pd_and_coasting(self) -> None:
        driver = FakeDriver()
        now = {"t": 1.0}
        w, h = 120, 80

        def _make_scene(cx: int, cy: int) -> tuple[int, int, bytes]:
            bg = (45, 50, 58)
            buf = bytearray(bg * (w * h))
            for y in range(max(0, cy - 7), min(h, cy + 8)):
                for x in range(max(0, cx - 8), min(w, cx + 9)):
                    i = (y * w + x) * 3
                    buf[i] = 220
                    buf[i + 1] = 160
                    buf[i + 2] = 50
            return (w, h, bytes(buf))

        cur_frame = {"val": _make_scene(w // 2, h // 2)}
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
            clock_fn=lambda: now["t"],
            frame_capturer=lambda: cur_frame["val"],
        )
        addr = ("127.0.0.1", 5006)
        ctrl._connected = True
        ctrl._client_addr = addr
        ctrl._last_packet_at = now["t"]
        ctrl._cine_active = True

        st_lock = ctrl.handle_action({"action": "lock_target", "tx": 0.5, "ty": 0.5}, addr)
        self.assertIn("w", st_lock["target"])
        self.assertIn("h", st_lock["target"])
        self.assertIn("vx", st_lock["target"])
        self.assertIn("vy", st_lock["target"])
        self.assertEqual(st_lock["target"]["state"], "locked")

        # Shift subject right and advance watchdog to verify PD gimbal mouse output.
        cur_frame["val"] = _make_scene(w // 2 + 12, h // 2)
        now["t"] += 0.1
        ctrl._last_packet_at = now["t"]
        ctrl.tick_watchdog()
        moves = [e for e in driver.events if e[0] == "move"]
        self.assertTrue(len(moves) > 0)
        self.assertGreater(moves[-1][1], 0)

        # Occlude for one frame -> coasting state keeps panning smoothly.
        driver.events.clear()
        cur_frame["val"] = (w, h, bytes([18, 18, 22] * (w * h)))
        now["t"] += 0.1
        ctrl._last_packet_at = now["t"]
        ctrl.tick_watchdog()
        snap = ctrl.snapshot()
        self.assertEqual(snap.target_mode, "coasting")
        self.assertEqual(len(snap.target_box), 2)
        self.assertEqual(len(snap.target_vel), 2)

    def test_visual_target_tracker_subpixel_and_camera_pan_compensation(self) -> None:
        from freecam_receiver.target_tracker import VisualTargetTracker

        w, h = 200, 112

        def _make_textured_subject(cx: int, cy: int, contrast: float = 1.0, bias: int = 0) -> bytes:
            bg = (
                max(0, min(255, int(48 * contrast) + bias)),
                max(0, min(255, int(52 * contrast) + bias)),
                max(0, min(255, int(60 * contrast) + bias)),
            )
            buf = bytearray(bg * (w * h))
            for y in range(max(0, cy - 10), min(h, cy + 11)):
                for x in range(max(0, cx - 12), min(w, cx + 13)):
                    stripe = 35 if ((x - cx) // 4 + (y - cy) // 4) % 2 == 0 else -20
                    i = (y * w + x) * 3
                    buf[i] = max(0, min(255, int((200 + stripe) * contrast) + bias))
                    buf[i + 1] = max(0, min(255, int((135 + stripe) * contrast) + bias))
                    buf[i + 2] = max(0, min(255, int((50 + stripe // 2) * contrast) + bias))
            return bytes(buf)

        tracker = VisualTargetTracker()
        f0 = _make_textured_subject(100, 56)
        self.assertTrue(tracker.lock_on_rgb(w, h, f0, 0.5, 0.5))

        # Camera pans right (+50 px): target shifts left on screen by ~50 * 0.16 / 70 = ~0.114 -> ~22.7 px.
        pan_dx = 50.0
        tracker.on_camera_pan(pan_dx, 0.0, 0.16, 0.16)
        shift_px = int(round((pan_dx * 0.16 / 70.0) * (w - 1)))
        f_pan = _make_textured_subject(100 - shift_px, 56, contrast=0.75, bias=18)
        _ex, _ey, conf, active = tracker.update_rgb(w, h, f_pan)
        self.assertTrue(active)
        self.assertGreater(conf, 0.55)
        self.assertLess(abs(tracker.vx), 0.03)
        self.assertIn("psr", tracker.snapshot())

    def test_web_ui_camera_motion_and_drone_af_assets(self) -> None:
        web_dir = ROOT / "web_ui"
        html = (web_dir / "index.html").read_text(encoding="utf-8")
        css = (web_dir / "style.css").read_text(encoding="utf-8")
        js = (web_dir / "app.js").read_text(encoding="utf-8")

        for token in ("btnCamMove", "btnCamLook", "btnScanOverlay", "camDistSlider", "camPip", "camPipCanvas", "camPipPts", "camMoveSensSlider", "hudToast", "smartNotif", "Auto Fokus"):
            self.assertIn(token, html)
        for token in (".cam-pip", ".hud-toast", ".smart-notif"):
            self.assertIn(token, css)
        for token in ("startCameraMotion", "stopCameraMotion", "analyzeCameraFrame", "showSmartNotif", "CAM_W = 160", "gridCols = 12", "gridRows = 9", "camLookMode", "cdidScan", "showScanOverlay", "IRLS", "AUTO FOKUS", "PREDIKSI", "MENCARI"):
            self.assertIn(token, js)
        self.assertNotIn("DRONE AF", js)
        self.assertNotIn("Drone Auto Focus", html)

    def test_camera_rotation_tracker_60_point_scan_and_direction(self) -> None:
        from freecam_receiver.rotation_tracker import CameraRotationTracker

        w, h = 200, 112

        def _make_grid_scene(dx: int = 0, dy: int = 0, zoom: float = 1.0) -> bytes:
            buf = bytearray([35, 38, 44] * (w * h))
            cx0, cy0 = w * 0.5, h * 0.5
            for y in range(h):
                sy = int(round((y - cy0) / zoom + cy0 - dy))
                for x in range(w):
                    sx = int(round((x - cx0) / zoom + cx0 - dx))
                    if (sx % 24) < 6 and (sy % 20) < 6:
                        i = (y * w + x) * 3
                        buf[i] = 210
                        buf[i + 1] = 195
                        buf[i + 2] = 150
            return bytes(buf)

        tracker = CameraRotationTracker()
        f0 = _make_grid_scene(0, 0, 1.0)
        tracker.scan_features_rgb(w, h, f0)

        # Shift scene left by 6px -> camera panned right with dense LK points.
        f1 = _make_grid_scene(-6, 0, 1.0)
        res = tracker.scan_features_rgb(w, h, f1)
        snap = tracker.scan_snapshot()
        self.assertGreaterEqual(res["inliers"], 18)
        self.assertGreater(res["d_yaw"], 0.5)
        self.assertEqual(snap["dir"], "Putar Kanan")
        self.assertGreaterEqual(len(snap["points"]), 18)

        # Subtle forward zoom (1.018) -> Maju.
        tracker.reset()
        tracker.scan_features_rgb(w, h, f0)
        f_fwd = _make_grid_scene(0, 0, 1.018)
        res_fwd = tracker.scan_features_rgb(w, h, f_fwd)
        self.assertGreater(res_fwd["div"], 0.0045)
        self.assertEqual(res_fwd["dir"], "Maju")

        # Subtle backward zoom (0.982) -> Mundur.
        tracker.reset()
        tracker.scan_features_rgb(w, h, f0)
        f_back = _make_grid_scene(0, 0, 0.982)
        res_back = tracker.scan_features_rgb(w, h, f_back)
        self.assertLess(res_back["div"], -0.0045)
        self.assertEqual(res_back["dir"], "Mundur")

    def test_controller_scans_even_when_unfocused_and_encodes_scan(self) -> None:
        from freecam_receiver.protocol import encode_status

        driver = FakeDriver()
        now = {"t": 1.0}
        w, h = 200, 112

        def _make_scene(dx: int = 0) -> tuple[int, int, bytes]:
            buf = bytearray([35, 38, 44] * (w * h))
            for y in range(h):
                for x in range(w):
                    if ((x - dx) % 24) < 6 and (y % 20) < 6:
                        i = (y * w + x) * 3
                        buf[i] = 210
                        buf[i + 1] = 195
                        buf[i + 2] = 150
            return (w, h, bytes(buf))

        frames = iter([_make_scene(0), _make_scene(-6)])
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(False, "Studio", "cdid-freecam-pc.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
            clock_fn=lambda: now["t"],
            frame_capturer=lambda: next(frames, _make_scene(-6)),
        )
        ctrl.tick_watchdog()
        now["t"] += 0.25
        ctrl.tick_watchdog()
        snap = ctrl.snapshot()
        self.assertGreaterEqual(snap.scan_inliers, 6)
        self.assertGreaterEqual(len(snap.scan_points), 6)

        encoded = encode_status(
            roblox_focused=False,
            connected=True,
            auto_freecam_triggered=False,
            active_keys=[],
            scan={"inliers": snap.scan_inliers, "dir": snap.scan_dir, "div": 0.0, "pts": []},
        )
        self.assertIn(b'"scan":', encoded)

    def test_roblox_scanner_overlay_module_and_window_rect(self) -> None:
        from freecam_receiver import overlay, window_focus

        self.assertEqual(overlay.WDA_EXCLUDEFROMCAPTURE, 0x00000011)
        self.assertTrue(overlay.WS_EX_TRANSPARENT)
        self.assertTrue(overlay.WS_EX_LAYERED)
        self.assertTrue(overlay.WS_EX_NOACTIVATE)
        with patch("freecam_receiver.window_focus.find_roblox_hwnd", return_value=0):
            self.assertIsNone(window_focus.get_roblox_window_rect())

    def test_installer_uninstall_and_version_helpers(self) -> None:
        from freecam_receiver import installer_ui

        self.assertTrue(callable(installer_ui.get_installed_version))
        self.assertTrue(callable(installer_ui.perform_uninstall))
        with patch("freecam_receiver.installer_ui._stop_running_installed_exe"), \
             patch("freecam_receiver.installer_ui.get_install_dir") as mock_dir, \
             patch("winreg.DeleteKey"):
            import tempfile

            with tempfile.TemporaryDirectory() as tmp:
                fake_dir = Path(tmp) / "CDID Freecam"
                fake_dir.mkdir(parents=True)
                (fake_dir / "cdid-freecam-pc.exe").write_bytes(b"exe")
                mock_dir.return_value = fake_dir
                steps: list[int] = []
                installer_ui.perform_uninstall(
                    on_progress=lambda pct, _msg: steps.append(pct),
                    self_delete=False,
                )
                self.assertEqual(steps[-1], 100)
                self.assertFalse(fake_dir.exists())

    def test_update_poller_checks_periodically_and_deduplicates(self) -> None:
        import time
        from freecam_receiver.updater import UPDATE_POLL_INTERVAL_SEC, UpdateInfo, UpdatePoller

        self.assertEqual(UPDATE_POLL_INTERVAL_SEC, 5.0)
        seq = iter([
            None,
            UpdateInfo("3.2.0", "https://example.com/3.2.0.exe", "", 100),
            UpdateInfo("3.2.0", "https://example.com/3.2.0.exe", "", 100),
            UpdateInfo("3.3.0", "https://example.com/3.3.0.exe", "", 120),
        ])
        calls = {"n": 0}
        notified: list[str] = []

        def _fake_check(_ver: str, timeout: float = 4.0) -> UpdateInfo | None:
            _ = timeout
            calls["n"] += 1
            return next(seq, None)

        poller = UpdatePoller(
            current_version="3.1.1",
            on_update=lambda info: notified.append(info.version),
            interval_sec=0.05,
            checker=_fake_check,
        )
        poller.start()
        deadline = time.monotonic() + 2.0
        while len(notified) < 2 and time.monotonic() < deadline:
            time.sleep(0.02)
        poller.stop()

        self.assertGreaterEqual(calls["n"], 4)
        self.assertEqual(notified, ["3.2.0", "3.3.0"])

    def test_launch_installer_update_forwards_source_installer(self) -> None:
        from freecam_receiver.updater import launch_installer_update

        with patch("freecam_receiver.updater.subprocess.Popen") as mock_popen:
            launch_installer_update(Path("C:/tmp/setup-new.exe"))
            cmd_without = mock_popen.call_args[0][0]
            self.assertNotIn("--source-installer", cmd_without)

            launch_installer_update(
                Path("C:/tmp/setup-new.exe"),
                source_installer=Path("C:/Downloads/cdid-freecam-setup.exe"),
            )
            cmd_with = mock_popen.call_args[0][0]
            self.assertIn("--source-installer", cmd_with)
            idx = cmd_with.index("--source-installer")
            self.assertEqual(cmd_with[idx + 1], str(Path("C:/Downloads/cdid-freecam-setup.exe")))

    def test_update_source_installer_overwrites_existing_external_exe(self) -> None:
        import tempfile
        from freecam_receiver import installer_ui

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            install_dir = base / "Programs" / "CDID Freecam"
            install_dir.mkdir(parents=True)
            target_exe = install_dir / "cdid-freecam-pc.exe"
            target_exe.write_bytes(b"old-app")

            src_exe = base / "temp" / "cdid-freecam-setup-3.3.1.exe"
            src_exe.parent.mkdir(parents=True)
            src_exe.write_bytes(b"new-installer-payload")

            old_installer = base / "Downloads" / "cdid-freecam-setup.exe"
            old_installer.parent.mkdir(parents=True)
            old_installer.write_bytes(b"old-installer-payload")

            # Overwrites valid existing external .exe
            updated = installer_ui._update_source_installer(
                src_exe, target_exe, install_dir, old_installer
            )
            self.assertEqual(updated, old_installer.resolve())
            self.assertEqual(old_installer.read_bytes(), b"new-installer-payload")

            # Skips missing file (never recreates deleted installer)
            missing = base / "Downloads" / "missing-setup.exe"
            self.assertIsNone(
                installer_ui._update_source_installer(src_exe, target_exe, install_dir, missing)
            )
            self.assertFalse(missing.exists())

            # Skips file inside install_dir
            inside = install_dir / "other-setup.exe"
            inside.write_bytes(b"keep-me")
            self.assertIsNone(
                installer_ui._update_source_installer(src_exe, target_exe, install_dir, inside)
            )
            self.assertEqual(inside.read_bytes(), b"keep-me")


if __name__ == "__main__":
    unittest.main()
