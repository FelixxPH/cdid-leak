"""Desktop Studio GUI, installer routing, and CLI entrypoint for CDID Freecam Studio."""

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
from .installer_ui import is_installed_location, run_installer_ui, run_uninstaller_ui
from .media_hub import MediaHub
from .permissions import has_firewall_rule, request_firewall_permission
from .protocol import CONTROL_PORT, DISCOVERY_PORT
from .qrcode_mini import encode_qr
from .server import FreecamServer, get_local_ip_for
from .updater import UpdateInfo, check_for_update, download_update, launch_installer_update
from .web_server import WEB_HTTP_PORT, WEB_HTTPS_PORT, WebControllerServer
from .win32_input import Win32SendInputDriver
from .window_focus import WindowFocusChecker


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="CDID Freecam Studio")
    parser.add_argument("--headless", action="store_true", help="Run without desktop window")
    parser.add_argument("--discovery-port", type=int, default=DISCOVERY_PORT)
    parser.add_argument("--control-port", type=int, default=CONTROL_PORT)
    parser.add_argument("--web-port", type=int, default=WEB_HTTP_PORT)
    parser.add_argument("--https-port", type=int, default=WEB_HTTPS_PORT)
    parser.add_argument("--no-auto-freecam", action="store_true")
    parser.add_argument("--no-rmb-look", action="store_true")
    parser.add_argument("--skip-firewall", action="store_true")
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--update", action="store_true")
    parser.add_argument("--uninstall", action="store_true")
    parser.add_argument("--silent", action="store_true")
    parser.add_argument("--wait-pid", type=int, default=None)
    parser.add_argument("--run-portable", action="store_true")
    return parser


def _run_headless(server: FreecamServer, web_server: WebControllerServer) -> None:
    print(
        f"CDID Freecam Studio v{__version__} | {web_server.access_url()} "
        f"| HTTP :{web_server.http_port} | HTTPS :{web_server.https_port}"
    )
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
        line = f"conn={snap.connected} tx={snap.transport} peer={snap.client_ip or '-'} roblox={snap.roblox_focused}"
        if line != last_line:
            print(line)
            last_line = line
        time.sleep(0.25)


def _find_icon_path() -> str | None:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    ico = base / "assets" / "cdid_freecam.ico"
    return str(ico) if ico.is_file() else None


def _find_asset_path(name: str) -> str | None:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    p = base / "assets" / name
    return str(p) if p.is_file() else None


def _apply_dark_titlebar(root) -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
        dark = ctypes.c_int(1)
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


def _draw_qr(canvas, url: str) -> None:
    canvas.delete("all")
    try:
        matrix = encode_qr(url)
    except Exception:
        canvas.create_text(78, 78, text="QR unavailable", fill="#64748B", font=("Segoe UI", 9))
        return
    n = len(matrix)
    quiet = 2
    total = n + quiet * 2
    size = 156
    cell = max(2, size // total)
    offset = (size - total * cell) // 2
    canvas.create_rectangle(0, 0, size, size, fill="#FFFFFF", outline="")
    for r in range(n):
        for c in range(n):
            if matrix[r][c]:
                x0 = offset + (c + quiet) * cell
                y0 = offset + (r + quiet) * cell
                canvas.create_rectangle(x0, y0, x0 + cell, y0 + cell, fill="#0D0E10", outline="")


def _run_studio_gui(
    server: FreecamServer,
    web_server: WebControllerServer,
    bt_server: BluetoothServer,
    skip_firewall: bool,
) -> None:
    import tkinter as tk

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
    root.title("CDID Freecam Studio")
    ico_path = _find_icon_path()
    if ico_path:
        try:
            root.iconbitmap(ico_path)
        except Exception:
            pass
    root.configure(bg=bg)
    root.resizable(True, True)

    state: dict = {
        "ready": False,
        "ip": "Mencari IP...",
        "url": "Menyiapkan server...",
        "qr_url": "",
        "https_ok": False,
        "fw_ok": skip_firewall,
        "fw_busy": False,
        "closing": False,
        "update_info": None,
        "update_status": "Memeriksa update...",
        "update_busy": False,
    }

    def copy_text(val: str, btn: tk.Button, restore_label: str) -> None:
        if not val or " " in val:
            return
        root.clipboard_clear()
        root.clipboard_append(val)
        btn.configure(text="Tersalin", fg=ok)
        root.after(1400, lambda: btn.configure(text=restore_label, fg=text_primary))

    # Header bar
    header = tk.Frame(root, bg=surface, padx=20, pady=12)
    header.pack(fill="x")
    tk.Frame(root, bg=border, height=1).pack(fill="x")

    brand = tk.Frame(header, bg=surface)
    brand.pack(side="left")
    logo_path = _find_asset_path("logo_studio.png")
    if logo_path:
        root._logo_img = tk.PhotoImage(file=logo_path)  # type: ignore[attr-defined]
        tk.Label(brand, image=root._logo_img, bg=surface, bd=0).pack(side="left", padx=(0, 12))  # type: ignore[attr-defined]

    tcol = tk.Frame(brand, bg=surface)
    tcol.pack(side="left")
    tk.Label(tcol, text="CDID Freecam Studio", font=("Segoe UI", 13, "bold"), fg=text_primary, bg=surface).pack(anchor="w")
    tk.Label(tcol, text=f"LixLabs  |  v{__version__}", font=("Segoe UI", 8), fg=muted, bg=surface).pack(anchor="w")

    right_hdr = tk.Frame(header, bg=surface)
    right_hdr.pack(side="right")
    update_lbl = tk.Label(right_hdr, text=state["update_status"], font=("Segoe UI", 8), fg=muted, bg=surface)
    update_lbl.pack(side="left", padx=(0, 10))

    def start_auto_update() -> None:
        info: UpdateInfo | None = state["update_info"]
        if info is None or state["update_busy"]:
            return
        state["update_busy"] = True
        update_btn.configure(state="disabled", text="Mengunduh...")

        def _worker() -> None:
            try:
                dl = download_update(
                    info,
                    on_progress=lambda got, tot: state.update(
                        update_status=f"Unduh {int(got * 100 / tot)}%" if tot else "Mengunduh..."
                    ),
                )
                state["update_status"] = "Membuka updater..."
                launch_installer_update(dl)
                state["closing"] = True
            except Exception as err:
                state["update_status"] = f"Update gagal: {err}"
                state["update_busy"] = False

        threading.Thread(target=_worker, name="fc-update-dl", daemon=True).start()

    update_btn = tk.Button(
        right_hdr,
        text="Update",
        command=start_auto_update,
        bg=cta,
        fg="#FFFFFF",
        activebackground="#2D7BEF",
        activeforeground="#FFFFFF",
        relief="flat",
        bd=0,
        font=("Segoe UI", 8, "bold"),
        padx=10,
        pady=5,
        cursor="hand2",
    )

    # Two-column studio body (auto-sized for high-DPI displays)
    body = tk.Frame(root, bg=bg, padx=18, pady=14)
    body.pack(fill="both", expand=True)
    body.grid_columnconfigure(0, weight=0, minsize=340)
    body.grid_columnconfigure(1, weight=1, minsize=400)
    body.grid_rowconfigure(0, weight=1)

    left = tk.Frame(body, bg=bg)
    left.grid(row=0, column=0, sticky="nsew", padx=(0, 14))

    right = tk.Frame(body, bg=bg)
    right.grid(row=0, column=1, sticky="nsew")

    def card(parent, title: str, pad_y: int = 10):
        box = tk.Frame(parent, bg=surface, highlightbackground=border, highlightthickness=1, padx=14, pady=pad_y)
        box.pack(fill="x", pady=(0, 10))
        tk.Label(box, text=title, font=("Segoe UI", 8, "bold"), fg=text_sub, bg=surface).pack(anchor="w")
        return box

    # Left: Phone Web Access + QR
    qr_card = card(left, "AKSES BROWSER HP (TANPA INSTALL)")
    url_lbl = tk.Label(
        qr_card,
        text="https://000.000.000.000:5443",
        font=("Consolas", 9, "bold"),
        fg=accent,
        bg=bg,
        padx=10,
        pady=7,
        anchor="w",
    )
    url_lbl.pack(fill="x", pady=(7, 8))

    copy_row = tk.Frame(qr_card, bg=surface)
    copy_row.pack(fill="x")
    btn_copy_url = tk.Button(
        copy_row,
        text="Salin URL",
        command=lambda: copy_text(state["url"], btn_copy_url, "Salin URL"),
        bg=cta,
        fg="#FFFFFF",
        activebackground="#2D7BEF",
        activeforeground="#FFFFFF",
        relief="flat",
        bd=0,
        font=("Segoe UI", 8, "bold"),
        padx=12,
        pady=6,
        cursor="hand2",
    )
    btn_copy_url.pack(side="left")

    btn_copy_ip = tk.Button(
        copy_row,
        text="Salin IP",
        command=lambda: copy_text(state["ip"], btn_copy_ip, "Salin IP"),
        bg=raised,
        fg=text_primary,
        activebackground=border,
        activeforeground=text_primary,
        relief="flat",
        bd=0,
        highlightbackground=border,
        highlightthickness=1,
        font=("Segoe UI", 8, "bold"),
        padx=12,
        pady=6,
        cursor="hand2",
    )
    btn_copy_ip.pack(side="left", padx=(8, 0))

    qr_wrap = tk.Frame(qr_card, bg=surface, pady=8)
    qr_wrap.pack(fill="x")
    qr_canvas = tk.Canvas(qr_wrap, width=156, height=156, bg="#FFFFFF", highlightthickness=1, highlightbackground=border)
    qr_canvas.pack()
    tk.Label(
        qr_wrap,
        text="Scan QR dari kamera HP di Wi-Fi yang sama",
        font=("Segoe UI", 8),
        fg=muted,
        bg=surface,
    ).pack(pady=(6, 0))

    # Left: Server & Firewall status
    srv_card = card(left, "STATUS SERVER & FIREWALL")

    def status_row(parent, label: str, first: bool = False):
        if not first:
            tk.Frame(parent, bg=border, height=1).pack(fill="x")
        r = tk.Frame(parent, bg=surface, pady=6)
        r.pack(fill="x")
        dot = tk.Canvas(r, width=9, height=9, bg=surface, highlightthickness=0)
        dot.pack(side="left", padx=(0, 8))
        oval = dot.create_oval(1, 1, 8, 8, fill=muted, outline="")
        tk.Label(r, text=label, font=("Segoe UI", 9), fg=text_sub, bg=surface).pack(side="left")
        wrap = tk.Frame(r, bg=surface)
        wrap.pack(side="right")
        val = tk.Label(wrap, text="-", font=("Segoe UI", 9, "bold"), fg=text_primary, bg=surface)
        val.pack(side="left")
        return dot, oval, val, wrap

    https_dot, https_oval, https_val, _ = status_row(srv_card, "HTTPS Gyro (:5443)", first=True)
    http_dot, http_oval, http_val, _ = status_row(srv_card, "HTTP Web (:5007)")
    fw_dot, fw_oval, fw_val, fw_right = status_row(srv_card, "Firewall LAN")

    def request_fw_async() -> None:
        if state["fw_busy"]:
            return
        state["fw_busy"] = True
        fw_btn.configure(text="Meminta...", state="disabled")

        def _worker() -> None:
            state["fw_ok"] = request_firewall_permission()
            state["fw_busy"] = False

        threading.Thread(target=_worker, name="fc-fw-req", daemon=True).start()

    fw_btn = tk.Button(
        fw_right,
        text="Izinkan",
        command=request_fw_async,
        bg=raised,
        fg=text_primary,
        relief="flat",
        bd=0,
        highlightbackground=border,
        highlightthickness=1,
        font=("Segoe UI", 8, "bold"),
        padx=8,
        pady=2,
        cursor="hand2",
    )

    # Right: Live Telemetry + Key Matrix
    tel_card = card(right, "TELEMETRI LIVE")
    conn_dot, conn_oval, conn_val, _ = status_row(tel_card, "Koneksi HP", first=True)
    focus_dot, focus_oval, focus_val, _ = status_row(tel_card, "Window Roblox")
    cine_dot, cine_oval, cine_val, _ = status_row(tel_card, "Mode Kamera")

    key_row = tk.Frame(tel_card, bg=surface, pady=6)
    key_row.pack(fill="x")
    key_badges: dict[str, tk.Label] = {}
    for idx, k in enumerate(("W", "A", "S", "D", "Q", "E", "Z", "C")):
        key_row.grid_columnconfigure(idx, weight=1, uniform="keys")
        lbl = tk.Label(
            key_row,
            text=k,
            font=("Consolas", 9, "bold"),
            fg=muted,
            bg=bg,
            highlightbackground=border,
            highlightthickness=1,
            pady=3,
        )
        lbl.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else 4, 0))
        key_badges[k] = lbl

    # Right: Quick Actions (2 clean rows so nothing clips at high DPI)
    act_card = card(right, "KONTROL CEPAT")
    act_grid = tk.Frame(act_card, bg=surface, pady=6)
    act_grid.pack(fill="x")
    for c in range(3):
        act_grid.grid_columnconfigure(c, weight=1, uniform="acts")

    def run_local_action(action: str) -> None:
        threading.Thread(
            target=lambda: server.controller.handle_action({"action": action}, ("127.0.0.1", 0)),
            daemon=True,
        ).start()

    act_defs = (
        ("Start Cine", lambda: run_local_action("start_cine"), True, 0, 0, 1),
        ("Reset Cine", lambda: run_local_action("reset_cine"), False, 0, 1, 1),
        ("Kalibrasi 90°", lambda: run_local_action("calibrate_pitch"), False, 0, 2, 1),
        ("Lepas Tombol", lambda: server.controller.release_all("Dilepas manual"), False, 1, 0, 2),
        ("Folder Foto", _open_media_folder, False, 1, 2, 1),
    )
    for label, cmd, primary, r_idx, c_idx, c_span in act_defs:
        btn = tk.Button(
            act_grid,
            text=label,
            command=cmd,
            bg=cta if primary else raised,
            fg="#FFFFFF" if primary else text_primary,
            activebackground="#2D7BEF" if primary else border,
            activeforeground="#FFFFFF",
            relief="flat",
            bd=0,
            highlightbackground=border,
            highlightthickness=0 if primary else 1,
            font=("Segoe UI", 8, "bold"),
            padx=8,
            pady=6,
            cursor="hand2",
        )
        btn.grid(row=r_idx, column=c_idx, columnspan=c_span, sticky="ew", padx=(0 if c_idx == 0 else 6, 0), pady=(0 if r_idx == 0 else 6, 0))

    # Right: Camera Tuning
    tune_card = card(right, "PENGATURAN KAMERA")
    slider_row = tk.Frame(tune_card, bg=surface, pady=4)
    slider_row.pack(fill="x")
    tk.Label(slider_row, text="Sensitivitas Gyro", font=("Segoe UI", 9), fg=text_sub, bg=surface).pack(side="left")
    sens_val_lbl = tk.Label(slider_row, text="1.0x", font=("Consolas", 9, "bold"), fg=accent, bg=surface)
    sens_val_lbl.pack(side="right")

    def on_sens(val: str) -> None:
        f = float(val)
        sens_val_lbl.configure(text=f"{f:.1f}x")
        server.controller.set_gyro_sensitivity(f)

    tk.Scale(
        tune_card,
        from_=0.3,
        to=2.5,
        resolution=0.1,
        orient="horizontal",
        showvalue=False,
        command=on_sens,
        bg=surface,
        fg=text_primary,
        troughcolor=bg,
        activebackground=accent,
        highlightthickness=0,
        bd=0,
    ).pack(fill="x")
    sens_scale_init = tune_card.winfo_children()[-1]
    sens_scale_init.set(1.0)

    chk_row = tk.Frame(tune_card, bg=surface, pady=2)
    chk_row.pack(fill="x")
    initial = server.snapshot()
    rmb_var = tk.BooleanVar(value=initial.look_hold_rmb)
    auto_var = tk.BooleanVar(value=initial.auto_freecam_enabled)
    for text, var, cmd in (
        ("Tahan Klik Kanan (RMB)", rmb_var, lambda: server.controller.set_look_hold_rmb(rmb_var.get())),
        ("Auto Shift+P", auto_var, lambda: server.controller.set_auto_freecam(auto_var.get())),
    ):
        tk.Checkbutton(
            chk_row,
            text=text,
            variable=var,
            command=cmd,
            fg=text_sub,
            bg=surface,
            activebackground=surface,
            activeforeground=text_primary,
            selectcolor=bg,
            font=("Segoe UI", 8),
            highlightthickness=0,
            cursor="hand2",
        ).pack(side="left", padx=(0, 14))

    # Right: Event log
    log_card = card(right, "LOG AKTIVITAS", pad_y=8)
    log_lbl = tk.Label(
        log_card,
        text="Memulai server...",
        font=("Consolas", 8),
        fg=text_sub,
        bg=bg,
        justify="left",
        anchor="nw",
        padx=8,
        pady=5,
        height=4,
    )
    log_lbl.pack(fill="x", pady=(6, 0))

    # Size window dynamically from actual rendered DPI dimensions so nothing ever clips.
    root.update_idletasks()
    scr_w = root.winfo_screenwidth()
    scr_h = root.winfo_screenheight()
    win_w = min(scr_w - 40, max(820, root.winfo_reqwidth() + 12))
    win_h = min(scr_h - 60, max(520, root.winfo_reqheight() + 12))
    sx = max(0, (scr_w - win_w) // 2)
    sy = max(20, (scr_h - win_h) // 2)
    root.geometry(f"{win_w}x{win_h}+{sx}+{sy}")
    root.minsize(win_w, win_h)
    _apply_dark_titlebar(root)
    url_lbl.configure(text=state["url"])

    def on_close() -> None:
        state["closing"] = True
        root.withdraw()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)

    def startup_worker() -> None:
        try:
            server.start()
        except OSError:
            pass
        try:
            web_server.start()
        except OSError:
            pass
        bt_server.start()
        state["ip"] = get_local_ip_for()
        state["https_ok"] = web_server.https_enabled
        state["url"] = web_server.access_url()
        state["ready"] = True
        if not skip_firewall:
            state["fw_ok"] = has_firewall_rule()

    def update_check_worker() -> None:
        info = check_for_update(__version__, timeout=5.0)
        if info is not None:
            state["update_info"] = info
            state["update_status"] = f"Update tersedia: v{info.version}"
        else:
            state["update_status"] = "Versi terbaru"

    threading.Thread(target=startup_worker, name="fc-startup", daemon=True).start()
    threading.Thread(target=update_check_worker, name="fc-upd-check", daemon=True).start()

    def refresh() -> None:
        if state["closing"]:
            try:
                root.destroy()
            except Exception:
                pass
            return

        url_lbl.configure(text=state["url"])
        if state["ready"] and state["url"] != state["qr_url"]:
            state["qr_url"] = state["url"]
            _draw_qr(qr_canvas, state["url"])

        update_lbl.configure(text=state["update_status"])
        if state["update_info"] is not None and not state["update_busy"]:
            update_btn.configure(text=f"Update v{state['update_info'].version}")
            if not update_btn.winfo_ismapped():
                update_btn.pack(side="left")

        if state["https_ok"]:
            https_val.configure(text="Aktif (Gyro)", fg=ok)
            https_dot.itemconfig(https_oval, fill=ok)
        elif state["ready"]:
            https_val.configure(text="Nonaktif", fg=warn)
            https_dot.itemconfig(https_oval, fill=warn)
        else:
            https_val.configure(text="Memulai...", fg=text_sub)
            https_dot.itemconfig(https_oval, fill=muted)

        http_val.configure(text="Aktif" if state["ready"] else "Memulai...", fg=ok if state["ready"] else text_sub)
        http_dot.itemconfig(http_oval, fill=ok if state["ready"] else muted)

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

        snap = server.snapshot()
        if snap.connected:
            conn_val.configure(text=f"{snap.transport} · {snap.client_ip}", fg=ok)
            conn_dot.itemconfig(conn_oval, fill=ok)
        else:
            conn_val.configure(text="Menunggu HP", fg=warn)
            conn_dot.itemconfig(conn_oval, fill=warn)

        if snap.roblox_focused:
            focus_val.configure(text="Fokus", fg=ok)
            focus_dot.itemconfig(focus_oval, fill=ok)
        elif web_server.roblox_running or server._last_roblox_running:
            focus_val.configure(text="Siap (Start Cine)", fg=accent)
            focus_dot.itemconfig(focus_oval, fill=accent)
        else:
            focus_val.configure(text="Buka Roblox", fg=text_sub)
            focus_dot.itemconfig(focus_oval, fill=muted)

        if snap.recording:
            cine_val.configure(text="Merekam", fg="#EF4444")
            cine_dot.itemconfig(cine_oval, fill="#EF4444")
        elif snap.cine_active:
            cine_val.configure(text="Cine Aktif", fg=ok)
            cine_dot.itemconfig(cine_oval, fill=ok)
        else:
            cine_val.configure(text="Standby", fg=text_sub)
            cine_dot.itemconfig(cine_oval, fill=muted)

        active = set(snap.active_keys)
        for k, lbl in key_badges.items():
            if k in active:
                lbl.configure(bg=cta, fg="#FFFFFF", highlightbackground=accent)
            else:
                lbl.configure(bg=bg, fg=muted, highlightbackground=border)

        if snap.event_log:
            log_lbl.configure(text="\n".join(snap.event_log[-6:]))

        root.after(200, refresh)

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

    if args.uninstall:
        return run_uninstaller_ui()

    if (
        args.install
        or args.update
        or (
            getattr(sys, "frozen", False)
            and not is_installed_location()
            and not args.run_portable
            and not args.headless
        )
    ):
        return run_installer_ui(
            auto_update=args.update,
            silent=args.silent,
            wait_pid=args.wait_pid,
        )

    driver = Win32SendInputDriver()
    focus = WindowFocusChecker()
    media_hub = MediaHub()
    controller = FreecamController(
        driver=driver,
        focus_checker=focus.check,
        auto_freecam_enabled=not args.no_auto_freecam if False else False,
        look_hold_rmb=not args.no_rmb_look,
        media_hub=media_hub,
    )
    server = FreecamServer(
        controller=controller,
        discovery_port=args.discovery_port,
        control_port=args.control_port,
        media_hub=media_hub,
        start_media_hub=False,
    )
    web_server = WebControllerServer(
        controller=controller,
        media_hub=media_hub,
        local_ip_provider=get_local_ip_for,
        http_port=args.web_port,
        https_port=args.https_port,
    )
    bt_server = BluetoothServer(controller=controller)
    atexit.register(bt_server.stop)
    atexit.register(web_server.stop)
    atexit.register(server.stop)

    try:
        if args.headless:
            server.start()
            web_server.start()
            bt_server.start()
            _run_headless(server, web_server)
        else:
            try:
                _run_studio_gui(server, web_server, bt_server, args.skip_firewall)
            except Exception as err:
                print(f"GUI tidak tersedia ({err}), beralih ke mode headless.")
                server.start()
                web_server.start()
                bt_server.start()
                _run_headless(server, web_server)
    finally:
        bt_server.stop()
        web_server.stop()
        server.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
