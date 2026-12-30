"""Desktop GUI and headless CLI entrypoint for CDID Freecam PC Receiver."""

from __future__ import annotations

import argparse
import atexit
import signal
import time

from . import __version__
from .bt_server import BluetoothServer
from .controller import FreecamController
from .media_hub import MediaHub
from .permissions import has_firewall_rule, install_to_local_appdata, request_firewall_permission
from .protocol import CONTROL_PORT, DISCOVERY_PORT
from .server import FreecamServer, get_local_ip_for
from .win32_input import Win32SendInputDriver
from .window_focus import WindowFocusChecker


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="CDID Freecam Controller PC Receiver")
    parser.add_argument("--headless", action="store_true", help="Run without desktop window")
    parser.add_argument("--discovery-port", type=int, default=DISCOVERY_PORT)
    parser.add_argument("--control-port", type=int, default=CONTROL_PORT)
    parser.add_argument("--no-auto-freecam", action="store_true")
    parser.add_argument("--no-rmb-look", action="store_true")
    parser.add_argument("--skip-firewall", action="store_true")
    parser.add_argument("--install", action="store_true")
    return parser


def _run_headless(server: FreecamServer, local_ip: str) -> None:
    print(f"CDID Freecam v{__version__} | {local_ip} | UDP {server.discovery_port}/{server.control_port}")
    stopped = False

    def _handle_signal(_sig, _frame) -> None:
        nonlocal stopped
        stopped = True

    signal.signal(signal.SIGINT, _handle_signal)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_signal)

    last_line = ""
    while not stopped:
        snap = server.snapshot()
        line = f"conn={snap.connected} peer={snap.client_ip or '-'} roblox={snap.roblox_focused}"
        if line != last_line:
            print(line)
            last_line = line
        time.sleep(0.25)


def _find_icon_path() -> str | None:
    import sys
    from pathlib import Path

    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    ico = base / "assets" / "cdid_freecam.ico"
    return str(ico) if ico.is_file() else None


def _run_gui(server: FreecamServer, local_ip: str, initial_fw_ok: bool, bt_active: bool) -> None:
    import tkinter as tk

    # Colors aligned strictly to DESIGN.md (Industrial Matte + Cobalt Blue).
    bg = "#0D0E10"
    surface = "#141619"
    raised = "#1C1F24"
    border = "#2A2E35"
    accent = "#5C9DFF"
    cta = "#2169D9"
    text_primary = "#F8FAFC"
    text_sub = "#94A3B8"
    ok = "#10B981"
    warn = "#F59E0B"

    root = tk.Tk()
    root.title("CDID Freecam")
    ico_path = _find_icon_path()
    if ico_path:
        try:
            root.iconbitmap(ico_path)
        except Exception:
            pass
    root.configure(bg=bg)
    root.resizable(False, False)
    root.geometry("380x262")

    header = tk.Frame(root, bg=bg, padx=20, pady=14)
    header.pack(fill="x")
    tk.Label(
        header,
        text="CDID Freecam",
        font=("Segoe UI", 14, "bold"),
        fg=text_primary,
        bg=bg,
    ).pack(side="left")
    tk.Label(
        header,
        text=local_ip,
        font=("Segoe UI", 10, "bold"),
        fg=accent,
        bg=bg,
    ).pack(side="right", pady=(3, 0))

    tk.Frame(root, bg=border, height=1).pack(fill="x", padx=20)

    panel = tk.Frame(
        root,
        bg=surface,
        highlightbackground=border,
        highlightthickness=1,
        padx=14,
        pady=12,
    )
    panel.pack(fill="x", padx=20, pady=14)

    conn_var = tk.StringVar(value="Menunggu HP")
    focus_var = tk.StringVar(value="Buka Roblox")
    fw_var = tk.StringVar(value="Firewall Aktif" if initial_fw_ok else "Firewall Perlu Izin")

    conn_lbl = tk.Label(panel, textvariable=conn_var, font=("Segoe UI", 10, "bold"), fg=warn, bg=surface)
    conn_lbl.grid(row=0, column=0, sticky="w")
    focus_lbl = tk.Label(panel, textvariable=focus_var, font=("Segoe UI", 9), fg=text_sub, bg=surface)
    focus_lbl.grid(row=1, column=0, sticky="w", pady=(6, 0))

    fw_row = tk.Frame(panel, bg=surface)
    fw_row.grid(row=2, column=0, sticky="we", pady=(6, 0))
    panel.grid_columnconfigure(0, weight=1)

    fw_lbl = tk.Label(
        fw_row,
        textvariable=fw_var,
        font=("Segoe UI", 9),
        fg=ok if initial_fw_ok else warn,
        bg=surface,
    )
    fw_lbl.pack(side="left")

    transport_text = "Wi-Fi / USB  |  BT Aktif" if bt_active else "Wi-Fi / USB  |  BT Off"
    tk.Label(
        panel,
        text=transport_text,
        font=("Segoe UI", 8),
        fg=text_sub,
        bg=surface,
    ).grid(row=3, column=0, sticky="w", pady=(6, 0))

    def allow_firewall() -> None:
        granted = request_firewall_permission()
        fw_var.set("Firewall Aktif" if granted else "Firewall Perlu Izin")
        fw_lbl.configure(fg=ok if granted else warn)
        if granted:
            fw_btn.pack_forget()

    fw_btn = tk.Button(
        fw_row,
        text="Izinkan",
        command=allow_firewall,
        bg=raised,
        fg=text_primary,
        activebackground=border,
        activeforeground=text_primary,
        relief="flat",
        bd=0,
        font=("Segoe UI", 8, "bold"),
        padx=10,
        pady=2,
        cursor="hand2",
    )
    if not initial_fw_ok:
        fw_btn.pack(side="right")

    footer = tk.Frame(root, bg=bg, padx=20, pady=4)
    footer.pack(fill="x")

    initial = server.snapshot()
    auto_var = tk.BooleanVar(value=initial.auto_freecam_enabled)
    tk.Checkbutton(
        footer,
        text="Auto Shift+P",
        variable=auto_var,
        command=lambda: server.controller.set_auto_freecam(auto_var.get()),
        fg=text_sub,
        bg=bg,
        activebackground=bg,
        activeforeground=text_primary,
        selectcolor=surface,
        font=("Segoe UI", 9),
        highlightthickness=0,
    ).pack(side="left")

    tk.Button(
        footer,
        text="Keluar",
        command=root.destroy,
        bg=surface,
        fg=text_primary,
        activebackground=raised,
        activeforeground=text_primary,
        relief="flat",
        bd=0,
        highlightbackground=border,
        highlightthickness=1,
        font=("Segoe UI", 9),
        padx=12,
        pady=6,
        cursor="hand2",
    ).pack(side="right")

    tk.Button(
        footer,
        text="Lepas",
        command=lambda: server.controller.release_all("Dilepas manual"),
        bg=cta,
        fg="#FFFFFF",
        activebackground=accent,
        activeforeground="#FFFFFF",
        relief="flat",
        bd=0,
        font=("Segoe UI", 9, "bold"),
        padx=12,
        pady=6,
        cursor="hand2",
    ).pack(side="right", padx=(0, 8))

    def refresh() -> None:
        snap = server.snapshot()
        if snap.connected:
            conn_var.set(f"Terhubung: {snap.client_ip}")
            conn_lbl.configure(fg=ok)
        else:
            conn_var.set("Menunggu HP")
            conn_lbl.configure(fg=warn)

        if snap.roblox_focused:
            focus_var.set("Roblox Fokus")
            focus_lbl.configure(fg=ok)
        else:
            focus_var.set("Buka Roblox")
            focus_lbl.configure(fg=text_sub)

        root.after(200, refresh)

    refresh()
    root.mainloop()


def _enable_dpi_awareness() -> None:
    import sys

    if sys.platform != "win32":
        return
    import ctypes

    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


def main(argv: list[str] | None = None) -> int:
    _enable_dpi_awareness()
    args = _build_parser().parse_args(argv)

    if args.install:
        install_to_local_appdata()

    fw_ok = True
    if not args.skip_firewall:
        fw_ok = has_firewall_rule()
        if not fw_ok and not args.headless:
            fw_ok = request_firewall_permission()

    driver = Win32SendInputDriver()
    focus = WindowFocusChecker()
    media_hub = MediaHub()
    controller = FreecamController(
        driver=driver,
        focus_checker=focus.check,
        auto_freecam_enabled=not args.no_auto_freecam,
        look_hold_rmb=not args.no_rmb_look,
        media_hub=media_hub,
    )
    server = FreecamServer(
        controller=controller,
        discovery_port=args.discovery_port,
        control_port=args.control_port,
        media_hub=media_hub,
    )
    bt_server = BluetoothServer(controller=controller)
    server.start()
    bt_active = bt_server.start()
    atexit.register(bt_server.stop)
    atexit.register(server.stop)
    local_ip = get_local_ip_for()

    try:
        if args.headless:
            _run_headless(server, local_ip)
        else:
            try:
                _run_gui(server, local_ip, fw_ok, bt_active)
            except Exception as err:
                print(f"GUI tidak tersedia ({err}), beralih ke mode headless.")
                _run_headless(server, local_ip)
    finally:
        bt_server.stop()
        server.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
