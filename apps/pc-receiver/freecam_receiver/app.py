"""Desktop GUI and headless CLI entrypoint for CDID Freecam PC Receiver."""

from __future__ import annotations

import argparse
import atexit
import os
import signal
import sys
import threading
import time
from pathlib import Path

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
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    ico = base / "assets" / "cdid_freecam.ico"
    return str(ico) if ico.is_file() else None


def _apply_dark_titlebar(root) -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
        dark = ctypes.c_int(1)
        # DWMWA_USE_IMMERSIVE_DARK_MODE (20) + DWMWA_CAPTION_COLOR (35 = 0x00100E0D BGR).
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))
        caption_bgr = ctypes.c_int(0x00100E0D)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption_bgr), ctypes.sizeof(caption_bgr))
    except Exception:
        pass


def _open_media_folder() -> None:
    user_profile = os.environ.get("USERPROFILE") or str(Path.home())
    folder = Path(user_profile) / "Pictures" / "CDID Freecam"
    folder.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        try:
            os.startfile(str(folder))  # noqa: S606
        except OSError:
            pass


def _run_gui(server: FreecamServer, bt_server: BluetoothServer, skip_firewall: bool) -> None:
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
    muted = "#64748B"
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

    w, h = 440, 352
    sx = (root.winfo_screenwidth() - w) // 2
    sy = max(40, (root.winfo_screenheight() - h) // 2)
    root.geometry(f"{w}x{h}+{sx}+{sy}")
    _apply_dark_titlebar(root)

    # Async startup state updated exclusively by background threads; polled by Tk mainloop.
    state = {
        "ready": False,
        "ip": "Mencari IP...",
        "fw_ok": skip_firewall,
        "fw_busy": False,
        "bt_active": False,
        "closing": False,
    }

    def copy_ip() -> None:
        ip = state["ip"]
        if not ip or " " in ip:
            return
        root.clipboard_clear()
        root.clipboard_append(ip)
        ip_btn.configure(text="Tersalin", fg=ok)
        root.after(1400, lambda: ip_btn.configure(text=state["ip"], fg=accent))

    # Header with crisp LixLabs mark + clickable LAN IP chip.
    header = tk.Frame(root, bg=bg, padx=22, pady=18)
    header.pack(fill="x")

    brand = tk.Frame(header, bg=bg)
    brand.pack(side="left")

    mark = tk.Canvas(brand, width=26, height=26, bg=bg, highlightthickness=0)
    mark.pack(side="left", padx=(0, 10))
    mark.create_rectangle(3, 3, 23, 23, fill="#2D7BEF", outline="")
    mark.create_rectangle(8, 7, 18, 19, fill=bg, outline="")
    mark.create_rectangle(12, 10, 18, 12, fill="#2D7BEF", outline="")
    mark.create_rectangle(12, 14, 18, 16, fill="#2D7BEF", outline="")

    title_col = tk.Frame(brand, bg=bg)
    title_col.pack(side="left")
    tk.Label(
        title_col,
        text="CDID Freecam",
        font=("Segoe UI", 14, "bold"),
        fg=text_primary,
        bg=bg,
    ).pack(anchor="w")
    tk.Label(
        title_col,
        text=f"LixLabs  |  v{__version__}",
        font=("Segoe UI", 8),
        fg=muted,
        bg=bg,
    ).pack(anchor="w")

    ip_btn = tk.Button(
        header,
        text="Mencari IP...",
        command=copy_ip,
        bg=surface,
        fg=accent,
        activebackground=raised,
        activeforeground=accent,
        relief="flat",
        bd=0,
        highlightbackground=border,
        highlightthickness=1,
        font=("Segoe UI", 9, "bold"),
        padx=10,
        pady=5,
        cursor="hand2",
    )
    ip_btn.pack(side="right")

    tk.Frame(root, bg=border, height=1).pack(fill="x", padx=22)

    # Status panel (clean hairline rows with solid dots).
    panel = tk.Frame(
        root,
        bg=surface,
        highlightbackground=border,
        highlightthickness=1,
        padx=16,
        pady=10,
    )
    panel.pack(fill="x", padx=22, pady=18)

    def make_row(parent: tk.Frame, title: str, first: bool = False):
        if not first:
            tk.Frame(parent, bg=border, height=1).pack(fill="x")
        row = tk.Frame(parent, bg=surface, pady=9)
        row.pack(fill="x")
        dot = tk.Canvas(row, width=10, height=10, bg=surface, highlightthickness=0)
        dot.pack(side="left", padx=(0, 10))
        oval = dot.create_oval(1, 1, 9, 9, fill=warn, outline="")
        tk.Label(row, text=title, font=("Segoe UI", 9), fg=text_sub, bg=surface).pack(side="left")
        right_wrap = tk.Frame(row, bg=surface)
        right_wrap.pack(side="right")
        val = tk.Label(right_wrap, text="-", font=("Segoe UI", 9, "bold"), fg=text_primary, bg=surface)
        val.pack(side="left")
        return dot, oval, val, right_wrap

    conn_dot, conn_oval, conn_val, _ = make_row(panel, "Koneksi HP", first=True)
    focus_dot, focus_oval, focus_val, _ = make_row(panel, "Window Roblox")
    tx_dot, tx_oval, tx_val, _ = make_row(panel, "Transport")
    fw_dot, fw_oval, fw_val, fw_right = make_row(panel, "Firewall LAN")

    def request_fw_async() -> None:
        if state["fw_busy"]:
            return
        state["fw_busy"] = True
        fw_btn.configure(text="Meminta...", state="disabled")

        def _worker() -> None:
            granted = request_firewall_permission()
            state["fw_ok"] = granted
            state["fw_busy"] = False

        threading.Thread(target=_worker, name="fc-fw-req", daemon=True).start()

    fw_btn = tk.Button(
        fw_right,
        text="Izinkan",
        command=request_fw_async,
        bg=raised,
        fg=text_primary,
        activebackground=border,
        activeforeground=text_primary,
        disabledforeground=muted,
        relief="flat",
        bd=0,
        highlightbackground=border,
        highlightthickness=1,
        font=("Segoe UI", 8, "bold"),
        padx=9,
        pady=2,
        cursor="hand2",
    )

    # Bottom action bar.
    opts = tk.Frame(root, bg=bg, padx=22)
    opts.pack(fill="x")

    initial = server.snapshot()
    auto_var = tk.BooleanVar(value=initial.auto_freecam_enabled)
    tk.Checkbutton(
        opts,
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
        cursor="hand2",
    ).pack(side="left")

    actions = tk.Frame(root, bg=bg, padx=22, pady=16)
    actions.pack(fill="x", side="bottom")

    release_btn = tk.Button(
        actions,
        text="Lepas Tombol",
        command=lambda: server.controller.release_all("Dilepas manual"),
        bg=cta,
        fg="#FFFFFF",
        activebackground="#2D7BEF",
        activeforeground="#FFFFFF",
        relief="flat",
        bd=0,
        font=("Segoe UI", 9, "bold"),
        padx=14,
        pady=8,
        cursor="hand2",
    )
    release_btn.pack(side="left")

    folder_btn = tk.Button(
        actions,
        text="Folder Foto",
        command=_open_media_folder,
        bg=surface,
        fg=text_primary,
        activebackground=raised,
        activeforeground=text_primary,
        relief="flat",
        bd=0,
        highlightbackground=border,
        highlightthickness=1,
        font=("Segoe UI", 9),
        padx=14,
        pady=8,
        cursor="hand2",
    )
    folder_btn.pack(side="left", padx=(8, 0))

    def on_close() -> None:
        state["closing"] = True
        root.withdraw()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)

    tk.Button(
        actions,
        text="Keluar",
        command=on_close,
        bg=surface,
        fg=text_sub,
        activebackground=raised,
        activeforeground=text_primary,
        relief="flat",
        bd=0,
        highlightbackground=border,
        highlightthickness=1,
        font=("Segoe UI", 9),
        padx=14,
        pady=8,
        cursor="hand2",
    ).pack(side="right")

    # Subtle hover transitions.
    release_btn.bind("<Enter>", lambda _e: release_btn.configure(bg="#2D7BEF"))
    release_btn.bind("<Leave>", lambda _e: release_btn.configure(bg=cta))
    folder_btn.bind("<Enter>", lambda _e: folder_btn.configure(bg=raised))
    folder_btn.bind("<Leave>", lambda _e: folder_btn.configure(bg=surface))

    def startup_worker() -> None:
        try:
            server.start()
        except OSError:
            pass
        state["bt_active"] = bt_server.start()
        state["ip"] = get_local_ip_for()
        state["ready"] = True
        if not skip_firewall:
            state["fw_ok"] = has_firewall_rule()

    threading.Thread(target=startup_worker, name="fc-startup", daemon=True).start()

    def refresh() -> None:
        if state["closing"]:
            return
        if ip_btn.cget("text") != "Tersalin":
            ip_btn.configure(text=state["ip"])

        snap = server.snapshot()
        if not state["ready"]:
            conn_val.configure(text="Memulai...", fg=text_sub)
            conn_dot.itemconfig(conn_oval, fill=muted)
        elif snap.connected:
            conn_val.configure(text=snap.client_ip or "Terhubung", fg=ok)
            conn_dot.itemconfig(conn_oval, fill=ok)
        else:
            conn_val.configure(text="Menunggu HP", fg=warn)
            conn_dot.itemconfig(conn_oval, fill=warn)

        if snap.roblox_focused:
            focus_val.configure(text="Fokus", fg=ok)
            focus_dot.itemconfig(focus_oval, fill=ok)
        elif server._last_roblox_running:
            focus_val.configure(text="Siap (Start Cine)", fg=accent)
            focus_dot.itemconfig(focus_oval, fill=accent)
        else:
            focus_val.configure(text="Buka Roblox", fg=text_sub)
            focus_dot.itemconfig(focus_oval, fill=muted)

        tx_text = "Wi-Fi / USB / BT" if state["bt_active"] else "Wi-Fi / USB"
        tx_val.configure(text=tx_text, fg=text_primary)
        tx_dot.itemconfig(tx_oval, fill=accent if state["ready"] else muted)

        if state["fw_ok"]:
            fw_val.configure(text="Aktif", fg=ok)
            fw_dot.itemconfig(fw_oval, fill=ok)
            fw_btn.pack_forget()
        else:
            fw_val.configure(text="Perlu izin", fg=warn)
            fw_dot.itemconfig(fw_oval, fill=warn)
            if not state["fw_busy"]:
                fw_btn.configure(text="Izinkan", state="normal")
            if not fw_btn.winfo_ismapped():
                fw_btn.pack(side="left", padx=(8, 0))

        root.after(250, refresh)

    refresh()
    root.mainloop()


def _enable_dpi_awareness() -> None:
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

    driver = Win32SendInputDriver()
    focus = WindowFocusChecker()
    media_hub = MediaHub()
    controller = FreecamController(
        driver=driver,
        focus_checker=focus.check,
        auto_freecam_enabled=False,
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
    atexit.register(bt_server.stop)
    atexit.register(server.stop)

    try:
        if args.headless:
            server.start()
            bt_server.start()
            _run_headless(server, get_local_ip_for())
        else:
            try:
                _run_gui(server, bt_server, args.skip_firewall)
            except Exception as err:
                print(f"GUI tidak tersedia ({err}), beralih ke mode headless.")
                server.start()
                bt_server.start()
                _run_headless(server, get_local_ip_for())
    finally:
        bt_server.stop()
        server.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
