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
from .capture import capture_roblox_recording, capture_roblox_rgb, capture_roblox_ui_state
from .controller import FreecamController
from .installer_ui import is_installed_location, run_installer_ui, run_uninstaller_ui
from .media_hub import MediaHub
from .permissions import (
    get_platform_permission_info,
    has_firewall_rule,
    open_macos_accessibility_settings,
    request_firewall_permission,
)
from .protocol import CONTROL_PORT, DISCOVERY_PORT, generate_access_code
from .qrcode_mini import encode_qr
from .server import FreecamServer, get_local_ip_for
from .updater import UPDATE_POLL_INTERVAL_SEC, UpdateInfo, UpdatePoller, download_update, launch_installer_update
from .web_server import WEB_HTTP_PORT, WEB_HTTPS_PORT, WebControllerServer
from .win32_input import create_input_driver
from .window_focus import WindowFocusChecker, center_cursor_in_roblox, set_roblox_topmost


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="CDID Freecam Studio")
    parser.add_argument("--headless", action="store_true", help="Run without desktop window")
    parser.add_argument("--discovery-port", type=int, default=DISCOVERY_PORT)
    parser.add_argument("--control-port", type=int, default=CONTROL_PORT)
    parser.add_argument("--web-port", type=int, default=WEB_HTTP_PORT)
    parser.add_argument("--https-port", type=int, default=WEB_HTTPS_PORT)
    parser.add_argument("--access-code", type=str, default="", help="Custom pairing access code (auto-generated if omitted)")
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
        f"| Kode Akses: {web_server.access_code or '-'} | Maks: 1 sesi "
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
        line = f"conn={snap.connected} ui={snap.ui_state} peer={snap.client_ip or '-'} roblox={snap.roblox_focused}"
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


def _draw_qr(canvas, url: str) -> None:
    canvas.delete("all")
    try:
        matrix = encode_qr(url)
    except Exception:
        canvas.create_text(78, 78, text="QR unavailable", fill="#8B95A5", font=("Segoe UI", 9))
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
    muted = "#8B95A5"
    ok = "#10B981"
    warn = "#F59E0B"
    ui_font = "Helvetica Neue" if sys.platform == "darwin" else ("Segoe UI" if sys.platform == "win32" else "DejaVu Sans")
    mono_font = "Menlo" if sys.platform == "darwin" else ("Consolas" if sys.platform == "win32" else "DejaVu Sans Mono")

    root = tk.Tk()
    root.title("CDID Freecam Studio")
    ico_path = _find_icon_path()
    if ico_path:
        try:
            root.iconbitmap(ico_path)
        except Exception:
            pass
    root.configure(bg=bg)
    root.resizable(False, False)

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
        "update_busy": False,
        "update_dismissed_version": "",
        "update_status": "",
        "update_banner_shown": False,
        "last_connected_ui": None,
    }

    def copy_text(val: str, btn: tk.Button, restore_label: str) -> None:
        if not val or " " in val:
            return
        root.clipboard_clear()
        root.clipboard_append(val)
        btn.configure(text="Tersalin", fg=ok)
        root.after(1400, lambda: btn.configure(text=restore_label, fg=text_primary))

    # Header bar
    header = tk.Frame(root, bg=surface, padx=18, pady=12)
    header.pack(fill="x")
    tk.Frame(root, bg=border, height=1).pack(fill="x")

    brand = tk.Frame(header, bg=surface)
    brand.pack(side="left")
    logo_path = _find_asset_path("logo_studio.png")
    if logo_path:
        root._logo_img = tk.PhotoImage(file=logo_path)  # type: ignore[attr-defined]
        tk.Label(brand, image=root._logo_img, bg=surface, bd=0).pack(side="left", padx=(0, 10))  # type: ignore[attr-defined]

    tcol = tk.Frame(brand, bg=surface)
    tcol.pack(side="left")
    tk.Label(tcol, text="CDID Freecam Studio", font=(ui_font, 12, "bold"), fg=text_primary, bg=surface).pack(anchor="w")
    tk.Label(tcol, text=f"v{__version__}", font=(ui_font, 8), fg=muted, bg=surface).pack(anchor="w")

    right_hdr = tk.Frame(header, bg=surface)
    right_hdr.pack(side="right")

    def start_auto_update() -> None:
        info: UpdateInfo | None = state["update_info"]
        if info is None or state["update_busy"]:
            return
        state["update_busy"] = True
        state["update_dismissed_version"] = ""
        state["update_status"] = "Mengunduh update..."
        update_btn.configure(state="disabled", text="Mengunduh...")
        banner_btn_now.configure(state="disabled", text="Mengunduh...")
        banner_btn_later.configure(state="disabled")

        def _on_progress(received: int, total: int) -> None:
            if total > 0:
                pct = min(100, int(received * 100 / total))
                state["update_status"] = f"Mengunduh {pct}%..."
            else:
                mb = received / (1024 * 1024)
                state["update_status"] = f"Mengunduh {mb:.1f} MB..."

        def _worker() -> None:
            try:
                dl = download_update(info, on_progress=_on_progress)
                state["update_status"] = "Membuka installer update..."
                launch_installer_update(dl)
                state["closing"] = True
            except Exception:
                state["update_status"] = "Gagal mengunduh update. Coba lagi."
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
        font=(ui_font, 8, "bold"),
        padx=10,
        pady=5,
        cursor="hand2",
    )

    # Single-column body
    body = tk.Frame(root, bg=bg, padx=16, pady=14)
    body.pack(fill="both", expand=True)

    # Inline update suggestion banner (shown automatically when 5s poller finds a newer version)
    update_banner = tk.Frame(body, bg=raised, highlightbackground=accent, highlightthickness=1, padx=12, pady=10)
    update_title_lbl = tk.Label(
        update_banner,
        text="Update tersedia",
        font=(ui_font, 9, "bold"),
        fg=text_primary,
        bg=raised,
        anchor="w",
    )
    update_title_lbl.pack(fill="x")
    update_sub_lbl = tk.Label(
        update_banner,
        text="Versi baru aplikasi sudah siap dipasang.",
        font=(ui_font, 8),
        fg="#CBD5E1",
        bg=raised,
        anchor="w",
        wraplength=332,
        justify="left",
    )
    update_sub_lbl.pack(fill="x", pady=(2, 8))
    banner_btns = tk.Frame(update_banner, bg=raised)
    banner_btns.pack(fill="x")
    banner_btn_now = tk.Button(
        banner_btns,
        text="Update sekarang",
        command=start_auto_update,
        bg=cta,
        fg="#FFFFFF",
        activebackground="#2D7BEF",
        activeforeground="#FFFFFF",
        relief="flat",
        bd=0,
        font=(ui_font, 8, "bold"),
        padx=10,
        pady=5,
        cursor="hand2",
    )
    banner_btn_now.pack(side="left")

    def dismiss_update_banner() -> None:
        info: UpdateInfo | None = state["update_info"]
        if info is not None:
            state["update_dismissed_version"] = info.version

    banner_btn_later = tk.Button(
        banner_btns,
        text="Nanti",
        command=dismiss_update_banner,
        bg=surface,
        fg=text_primary,
        activebackground=border,
        activeforeground=text_primary,
        relief="flat",
        bd=0,
        highlightbackground=border,
        highlightthickness=1,
        font=(ui_font, 8, "bold"),
        padx=10,
        pady=5,
        cursor="hand2",
    )
    banner_btn_later.pack(side="left", padx=(6, 0))

    # Pairing card (hides QR while connected)
    pair_card = tk.Frame(body, bg=surface, highlightbackground=border, highlightthickness=1, padx=14, pady=12)
    pair_card.pack(fill="x", pady=(0, 10))

    pairing_wrap = tk.Frame(pair_card, bg=surface)
    pairing_wrap.pack(fill="x")

    tk.Label(pairing_wrap, text="AKSES HP", font=(ui_font, 8, "bold"), fg=text_sub, bg=surface).pack(anchor="w")

    qr_wrap = tk.Frame(pairing_wrap, bg=surface, pady=8)
    qr_wrap.pack(fill="x")
    qr_canvas = tk.Canvas(qr_wrap, width=156, height=156, bg="#FFFFFF", highlightthickness=1, highlightbackground=border)
    qr_canvas.pack()
    tk.Label(qr_wrap, text="Scan QR", font=(ui_font, 8), fg=muted, bg=surface).pack(pady=(6, 0))

    url_lbl = tk.Label(
        pairing_wrap,
        text="Menyiapkan server...",
        font=(mono_font, 8, "bold"),
        fg=accent,
        bg=bg,
        padx=10,
        pady=6,
        anchor="w",
    )
    url_lbl.pack(fill="x", pady=(2, 6))

    code_row = tk.Frame(pairing_wrap, bg=bg, padx=10, pady=6)
    code_row.pack(fill="x", pady=(0, 8))
    tk.Label(code_row, text="KODE", font=(ui_font, 7, "bold"), fg=muted, bg=bg).pack(side="left")
    code_lbl = tk.Label(code_row, text=web_server.access_code or "-", font=(mono_font, 10, "bold"), fg=text_primary, bg=bg)
    code_lbl.pack(side="right")

    copy_row = tk.Frame(pairing_wrap, bg=surface)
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
        font=(ui_font, 8, "bold"),
        padx=10,
        pady=6,
        cursor="hand2",
    )
    btn_copy_url.pack(side="left")

    btn_copy_code = tk.Button(
        copy_row,
        text="Salin Kode",
        command=lambda: copy_text(web_server.access_code, btn_copy_code, "Salin Kode"),
        bg=raised,
        fg=text_primary,
        activebackground=border,
        activeforeground=text_primary,
        relief="flat",
        bd=0,
        highlightbackground=border,
        highlightthickness=1,
        font=(ui_font, 8, "bold"),
        padx=10,
        pady=6,
        cursor="hand2",
    )
    btn_copy_code.pack(side="left", padx=(6, 0))

    def rotate_code_action() -> None:
        new_code = web_server.controller.rotate_access_code()
        web_server.kick_active_session("Kode akses diperbarui")
        code_lbl.configure(text=new_code)
        if state["ready"]:
            state["url"] = web_server.access_url()

    btn_rotate_code = tk.Button(
        copy_row,
        text="Kode Baru",
        command=rotate_code_action,
        bg=raised,
        fg=text_primary,
        activebackground=border,
        activeforeground=text_primary,
        relief="flat",
        bd=0,
        highlightbackground=border,
        highlightthickness=1,
        font=(ui_font, 8, "bold"),
        padx=10,
        pady=6,
        cursor="hand2",
    )
    btn_rotate_code.pack(side="left", padx=(6, 0))

    # Connected compact view (replaces QR while phone is connected)
    connected_wrap = tk.Frame(pair_card, bg=surface)
    conn_info_row = tk.Frame(connected_wrap, bg=surface)
    conn_info_row.pack(fill="x")
    conn_dot = tk.Canvas(conn_info_row, width=9, height=9, bg=surface, highlightthickness=0)
    conn_dot.pack(side="left", padx=(0, 8))
    conn_dot.create_oval(1, 1, 8, 8, fill=ok, outline="")
    conn_ip_lbl = tk.Label(conn_info_row, text="Terhubung", font=(ui_font, 9, "bold"), fg=ok, bg=surface)
    conn_ip_lbl.pack(side="left")

    kick_btn = tk.Button(
        conn_info_row,
        text="Putus",
        command=lambda: web_server.kick_active_session("Sesi diputus dari PC"),
        bg=raised,
        fg="#FCA5A5",
        activebackground=border,
        activeforeground="#FFFFFF",
        relief="flat",
        bd=0,
        highlightbackground=border,
        highlightthickness=1,
        font=(ui_font, 8, "bold"),
        padx=10,
        pady=4,
        cursor="hand2",
    )
    kick_btn.pack(side="right")

    # Compact status card (3 rows only)
    srv_card = tk.Frame(body, bg=surface, highlightbackground=border, highlightthickness=1, padx=14, pady=8)
    srv_card.pack(fill="x")

    def status_row(parent, label: str, first: bool = False):
        if not first:
            tk.Frame(parent, bg=border, height=1).pack(fill="x")
        r = tk.Frame(parent, bg=surface, pady=6)
        r.pack(fill="x")
        dot = tk.Canvas(r, width=9, height=9, bg=surface, highlightthickness=0)
        dot.pack(side="left", padx=(0, 8))
        oval = dot.create_oval(1, 1, 8, 8, fill=muted, outline="")
        tk.Label(r, text=label, font=(ui_font, 9), fg=text_sub, bg=surface).pack(side="left")
        wrap = tk.Frame(r, bg=surface)
        wrap.pack(side="right")
        val = tk.Label(wrap, text="-", font=(ui_font, 9, "bold"), fg=text_primary, bg=surface)
        val.pack(side="left")
        return dot, oval, val, wrap

    perm_label, perm_init_ok, perm_btn_text = get_platform_permission_info()
    focus_dot, focus_oval, focus_val, _ = status_row(srv_card, "Roblox", first=True)
    srv_dot, srv_oval, srv_val, _ = status_row(srv_card, "Server")
    fw_dot, fw_oval, fw_val, fw_right = status_row(srv_card, perm_label)

    # Live CDID Scanner card (shows tracked corner dots, motion vectors, horizon roll, and Auto Fokus box)
    scan_card = tk.Frame(body, bg=surface, highlightbackground=border, highlightthickness=1, padx=14, pady=10)
    scan_card.pack(fill="x", pady=(10, 0))
    scan_hdr = tk.Frame(scan_card, bg=surface)
    scan_hdr.pack(fill="x", pady=(0, 6))
    tk.Label(scan_hdr, text="SCANNER CDID", font=(ui_font, 8, "bold"), fg=text_sub, bg=surface).pack(side="left")
    scan_meta_lbl = tk.Label(scan_hdr, text="0 titik · Diam", font=(ui_font, 8, "bold"), fg="#CBD5E1", bg=surface)
    scan_meta_lbl.pack(side="right")

    scan_canvas_w = 364
    scan_canvas_h = 156
    scan_canvas = tk.Canvas(
        scan_card,
        width=scan_canvas_w,
        height=scan_canvas_h,
        bg=bg,
        highlightthickness=1,
        highlightbackground=border,
    )
    scan_canvas.pack()

    scan_rot_lbl = tk.Label(
        scan_card,
        text="Yaw +0°  Pitch +0°  Roll +0°",
        font=(mono_font, 8),
        fg=text_primary,
        bg=surface,
        anchor="center",
    )
    scan_rot_lbl.pack(fill="x", pady=(6, 0))

    def request_fw_async() -> None:
        if state["fw_busy"]:
            return
        if sys.platform == "darwin":
            open_macos_accessibility_settings()
            return
        state["fw_busy"] = True
        fw_btn.configure(text="Meminta...", state="disabled")

        def _worker() -> None:
            state["fw_ok"] = request_firewall_permission()
            state["fw_busy"] = False

        threading.Thread(target=_worker, name="fc-fw-req", daemon=True).start()

    fw_btn = tk.Button(
        fw_right,
        text=perm_btn_text or "Izinkan",
        command=request_fw_async,
        bg=raised,
        fg=text_primary,
        relief="flat",
        bd=0,
        highlightbackground=border,
        highlightthickness=1,
        font=(ui_font, 8, "bold"),
        padx=8,
        pady=2,
        cursor="hand2",
    )

    def fit_window() -> None:
        root.update_idletasks()
        win_w = 424
        win_h = max(180, root.winfo_reqheight() + 4)
        scr_w = root.winfo_screenwidth()
        scr_h = root.winfo_screenheight()
        sx = max(0, (scr_w - win_w) // 2)
        sy = max(24, (scr_h - win_h) // 2)
        root.geometry(f"{win_w}x{win_h}+{sx}+{sy}")

    fit_window()
    _apply_dark_titlebar(root)

    def _on_update_found(info: UpdateInfo) -> None:
        state["update_info"] = info
        state["update_status"] = "Versi baru aplikasi sudah siap dipasang."
        web_server.latest_update_version = info.version

    update_poller = UpdatePoller(
        current_version=__version__,
        interval_sec=UPDATE_POLL_INTERVAL_SEC,
        on_update=_on_update_found,
    )

    def on_close() -> None:
        state["closing"] = True
        update_poller.stop()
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
        state["ip"] = get_local_ip_for()
        state["https_ok"] = web_server.https_enabled
        state["url"] = web_server.access_url()
        state["ready"] = True
        if not skip_firewall:
            state["fw_ok"] = has_firewall_rule() if sys.platform == "win32" else perm_init_ok

    threading.Thread(target=startup_worker, name="fc-startup", daemon=True).start()
    update_poller.start()

    def refresh() -> None:
        if state["closing"]:
            try:
                root.destroy()
            except Exception:
                pass
            return

        snap = server.snapshot()
        url_lbl.configure(text=state["url"])
        code_lbl.configure(text=web_server.access_code or "-")

        if state["ready"] and state["url"] != state["qr_url"]:
            state["qr_url"] = state["url"]
            _draw_qr(qr_canvas, state["url"])

        # Hide QR pairing block while connected; bring it back on disconnect.
        if snap.connected != state["last_connected_ui"]:
            state["last_connected_ui"] = snap.connected
            if snap.connected:
                pairing_wrap.pack_forget()
                connected_wrap.pack(fill="x")
            else:
                connected_wrap.pack_forget()
                pairing_wrap.pack(fill="x")
            fit_window()

        if snap.connected:
            conn_ip_lbl.configure(text=f"Terhubung · {snap.client_ip}")

        upd_info: UpdateInfo | None = state["update_info"]
        if upd_info is not None:
            update_title_lbl.configure(text=f"Update v{upd_info.version} tersedia")
            sub_msg = state["update_status"] or "Versi baru aplikasi sudah siap dipasang."
            update_sub_lbl.configure(text=sub_msg)
            if state["update_busy"]:
                update_btn.configure(state="disabled", text="Mengunduh...")
                banner_btn_now.configure(state="disabled", text="Mengunduh...")
                banner_btn_later.configure(state="disabled")
            else:
                update_btn.configure(state="normal", text=f"Update v{upd_info.version}")
                banner_btn_now.configure(state="normal", text="Update sekarang")
                banner_btn_later.configure(state="normal")
            if not update_btn.winfo_ismapped():
                update_btn.pack(side="left")

            should_show_banner = upd_info.version != state["update_dismissed_version"]
            if should_show_banner != state["update_banner_shown"]:
                state["update_banner_shown"] = should_show_banner
                if should_show_banner:
                    update_banner.pack(before=pair_card, fill="x", pady=(0, 10))
                else:
                    update_banner.pack_forget()
                fit_window()

        if state["https_ok"]:
            srv_val.configure(text=f"HTTPS :{web_server.https_port}", fg=ok)
            srv_dot.itemconfig(srv_oval, fill=ok)
        elif state["ready"]:
            srv_val.configure(text=f"HTTP :{web_server.http_port}", fg=warn)
            srv_dot.itemconfig(srv_oval, fill=warn)
        else:
            srv_val.configure(text="Memulai...", fg=text_sub)
            srv_dot.itemconfig(srv_oval, fill=muted)

        if state["fw_ok"]:
            fw_val.configure(text="Aktif", fg=ok)
            fw_dot.itemconfig(fw_oval, fill=ok)
            fw_btn.pack_forget()
        else:
            fw_val.configure(text="Perlu izin" if perm_btn_text else "Belum ada", fg=warn)
            fw_dot.itemconfig(fw_oval, fill=warn)
            if perm_btn_text:
                if not state["fw_busy"]:
                    fw_btn.configure(text=perm_btn_text, state="normal")
                if not fw_btn.winfo_ismapped():
                    fw_btn.pack(side="left", padx=(8, 0))

        if snap.roblox_focused:
            if snap.ui_state == "menu_open":
                focus_val.configure(text="Menu", fg=warn)
                focus_dot.itemconfig(focus_oval, fill=warn)
            elif snap.ui_state == "freecam_off":
                focus_val.configure(text="Cine OFF", fg=warn)
                focus_dot.itemconfig(focus_oval, fill=warn)
            elif snap.ui_state == "freecam_on":
                focus_val.configure(text="Cine ON", fg=ok)
                focus_dot.itemconfig(focus_oval, fill=ok)
            else:
                focus_val.configure(text="Fokus", fg=ok)
                focus_dot.itemconfig(focus_oval, fill=ok)
        elif web_server.roblox_running or server._last_roblox_running:
            focus_val.configure(text="Siap", fg=accent)
            focus_dot.itemconfig(focus_oval, fill=accent)
        else:
            focus_val.configure(text="Buka Roblox", fg=text_sub)
            focus_dot.itemconfig(focus_oval, fill=muted)

        # Render live CDID feature scanner dots, long motion vectors, horizon roll, and Auto Fokus box
        scan_meta_lbl.configure(text=f"{snap.scan_inliers} titik · {snap.scan_dir}")
        scan_rot_lbl.configure(
            text=f"Yaw {snap.cam_rot[0]:+.0f}°  Pitch {snap.cam_rot[1]:+.0f}°  Miring {snap.cam_rot[2]:+.0f}°  Maju {snap.scan_div * 100:+.1f}%"
        )
        scan_canvas.delete("all")
        import math as _math

        # Subtle 3x3 guide grid + center crosshair
        for frac in (1 / 3, 2 / 3):
            gx = scan_canvas_w * frac
            gy = scan_canvas_h * frac
            scan_canvas.create_line(gx, 0, gx, scan_canvas_h, fill=raised, width=1)
            scan_canvas.create_line(0, gy, scan_canvas_w, gy, fill=raised, width=1)

        roll_rad = _math.radians(snap.cam_rot[2])
        cx_s = scan_canvas_w * 0.5
        cy_s = scan_canvas_h * 0.5
        half_len = scan_canvas_w * 0.38
        hx = _math.cos(roll_rad) * half_len
        hy = _math.sin(roll_rad) * half_len
        scan_canvas.create_line(cx_s - hx, cy_s - hy, cx_s + hx, cy_s + hy, fill=accent, width=1, dash=(4, 4))
        scan_canvas.create_line(cx_s - 6, cy_s, cx_s + 6, cy_s, fill="#CBD5E1", width=1)
        scan_canvas.create_line(cx_s, cy_s - 6, cx_s, cy_s + 6, fill="#CBD5E1", width=1)

        if snap.scan_points:
            for nx, ny, ux, vy, is_inlier in snap.scan_points:
                px = nx * scan_canvas_w
                py = ny * scan_canvas_h
                if is_inlier:
                    mag = _math.hypot(ux, vy)
                    if mag > 0.08:
                        vx_e = px + max(-48.0, min(48.0, ux * 6.5))
                        vy_e = py + max(-36.0, min(36.0, vy * 6.5))
                        scan_canvas.create_line(px, py, vx_e, vy_e, fill=ok, width=1.5)
                        scan_canvas.create_oval(vx_e - 1.5, vy_e - 1.5, vx_e + 1.5, vy_e + 1.5, fill=ok, outline="")
                    scan_canvas.create_oval(px - 2.5, py - 2.5, px + 2.5, py + 2.5, fill=ok, outline="")
                else:
                    scan_canvas.create_oval(px - 1.8, py - 1.8, px + 1.8, py + 1.8, fill=warn, outline="")
        else:
            scan_canvas.create_text(
                cx_s,
                cy_s,
                text="Menunggu layar CDID...",
                fill="#CBD5E1",
                font=(ui_font, 8),
            )

        if snap.target_state[0]:
            tx = snap.target_state[1] * scan_canvas_w
            ty = snap.target_state[2] * scan_canvas_h
            bw = max(18.0, snap.target_box[0] * scan_canvas_w)
            bh = max(18.0, snap.target_box[1] * scan_canvas_h)
            af_color = ok if snap.target_mode == "locked" else warn
            scan_canvas.create_rectangle(
                tx - bw * 0.5,
                ty - bh * 0.5,
                tx + bw * 0.5,
                ty + bh * 0.5,
                outline=af_color,
                width=2,
            )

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
            (getattr(sys, "frozen", False) or "__compiled__" in globals())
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

    driver = create_input_driver()
    focus = WindowFocusChecker()
    media_hub = MediaHub()
    access_code = (args.access_code or "").strip().upper() or generate_access_code()
    controller = FreecamController(
        driver=driver,
        focus_checker=focus.check,
        auto_freecam_enabled=False,
        look_hold_rmb=not args.no_rmb_look,
        media_hub=media_hub,
        access_code=access_code,
        ui_state_detector=capture_roblox_ui_state,
        recording_detector=capture_roblox_recording,
        topmost_setter=set_roblox_topmost,
        cursor_centerer=center_cursor_in_roblox,
        frame_capturer=lambda: capture_roblox_rgb(200),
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
    atexit.register(web_server.stop)
    atexit.register(server.stop)

    try:
        if args.headless:
            server.start()
            web_server.start()
            _run_headless(server, web_server)
        else:
            try:
                _run_studio_gui(server, web_server, args.skip_firewall)
            except Exception as err:
                print(f"GUI tidak tersedia ({err}), beralih ke mode headless.")
                server.start()
                web_server.start()
                _run_headless(server, web_server)
    finally:
        controller.force_disconnect("Studio ditutup")
        web_server.stop()
        server.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
