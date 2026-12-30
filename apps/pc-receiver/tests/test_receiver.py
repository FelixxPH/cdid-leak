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
                ("down", "R"),
                ("up", "R"),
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
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(focused["value"], "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
            photo_capturer=fake_capture,
        )
        addr = ("127.0.0.1", 5006)
        st_photo = ctrl.handle_action({"action": "capture_photo", "aspect": "21:9"}, addr)
        self.assertEqual(captured, ["21:9"])
        self.assertIn("CDID_test.png", st_photo["message"])

        st_rec_on = ctrl.handle_action({"action": "toggle_video"}, addr)
        self.assertTrue(st_rec_on["recording"])
        self.assertEqual(driver.events, [("win_alt_r",)])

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
        self.assertEqual(driver.events[0], ("rmb_down",))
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


class BluetoothTests(unittest.TestCase):
    def test_handles_unavailable_bluetooth_gracefully(self) -> None:
        from freecam_receiver.bt_server import BluetoothServer

        driver = FakeDriver()
        ctrl = FreecamController(
            driver=driver,
            focus_checker=lambda: FocusInfo(True, "Roblox", "RobloxPlayerBeta.exe"),
            auto_freecam_enabled=False,
            sleep_fn=lambda _s: None,
        )
        bt = BluetoothServer(ctrl)
        started = bt.start()
        self.assertIsInstance(started, bool)
        bt.stop()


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


if __name__ == "__main__":
    unittest.main()
