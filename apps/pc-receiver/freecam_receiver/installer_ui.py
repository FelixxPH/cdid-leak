"""Custom DESIGN.md installer & uninstaller UI for CDID Freecam Studio."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Callable

from . import __version__
from .permissions import request_firewall_permission
from .updater import check_for_update, download_update, is_newer, launch_installer_update

APP_DISPLAY_NAME = "CDID Freecam Studio"
INSTALLED_EXE_NAME = "cdid-freecam-pc.exe"
UNINSTALL_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\LixLabsCDIDFreecam"
CREATE_NO_WINDOW = 0x08000000


def get_install_dir() -> Path:
    local_app = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(local_app) / "Programs" / "CDID Freecam"


def get_installed_exe() -> Path:
    return get_install_dir() / INSTALLED_EXE_NAME


def get_installed_version() -> str:
    if sys.platform != "win32":
        return ""
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_REG_KEY) as key:
            val, _ = winreg.QueryValueEx(key, "DisplayVersion")
            return str(val).strip()
    except OSError:
        return ""


def get_saved_installer_path() -> Path | None:
    if sys.platform != "win32":
        return None
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_REG_KEY) as key:
            val, _ = winreg.QueryValueEx(key, "InstallerPath")
            text = str(val).strip()
            return Path(text) if text else None
    except OSError:
        return None


def _is_temp_path(path: Path) -> bool:
    try:
        p_res = path.resolve()
        tmp_res = Path(tempfile.gettempdir()).resolve()
        return p_res == tmp_res or tmp_res in p_res.parents
    except OSError:
        return False


def perform_uninstall(
    on_progress: Callable[[int, str], None] | None = None,
    self_delete: bool = False,
) -> None:
    report = on_progress or (lambda _pct, _msg: None)
    report(15, "Menutup aplikasi yang sedang berjalan...")
    _stop_running_installed_exe()

    report(45, "Menghapus shortcut...")
    if os.environ.get("APPDATA"):
        sm_lnk = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / f"{APP_DISPLAY_NAME}.lnk"
        sm_lnk.unlink(missing_ok=True)
    desk = Path(os.environ.get("USERPROFILE") or str(Path.home())) / "Desktop" / f"{APP_DISPLAY_NAME}.lnk"
    desk.unlink(missing_ok=True)

    report(70, "Menghapus entri Windows...")
    if sys.platform == "win32":
        import winreg

        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_REG_KEY)
        except OSError:
            pass

    report(88, "Menghapus folder instalasi...")
    install_dir = get_install_dir()
    if install_dir.exists():
        inside_dir = False
        try:
            inside_dir = get_current_exe_path().parent == install_dir.resolve()
        except OSError:
            pass
        if (self_delete or inside_dir) and sys.platform == "win32":
            subprocess.Popen(
                ["cmd", "/c", f'timeout /t 2 >nul & rmdir /s /q "{install_dir}"'],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=CREATE_NO_WINDOW,
            )
        else:
            shutil.rmtree(install_dir, ignore_errors=True)
    report(100, "Aplikasi berhasil dihapus.")


def is_frozen_binary() -> bool:
    return bool(getattr(sys, "frozen", False) or "__compiled__" in globals())


def _powershell_exe() -> str:
    return shutil.which("powershell") or r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"


def get_current_exe_path() -> Path:
    candidates: list[Path] = []
    onefile = os.environ.get("NUITKA_ONEFILE_BINARY")
    if onefile:
        candidates.append(Path(onefile))
    if sys.argv and sys.argv[0]:
        arg0 = Path(sys.argv[0])
        if arg0.suffix.lower() == ".exe":
            candidates.append(arg0)
        compiled = globals().get("__compiled__")
        containing = getattr(compiled, "containing_dir", None) if compiled is not None else None
        if containing:
            candidates.append(Path(containing) / arg0.name)
    candidates.append(Path(sys.executable))

    for cand in candidates:
        try:
            resolved = cand.resolve()
            if resolved.is_file():
                return resolved
        except OSError:
            continue
    return Path(sys.executable).resolve()


def is_installed_location() -> bool:
    if not is_frozen_binary():
        return False
    try:
        return get_current_exe_path().parent == get_install_dir().resolve()
    except OSError:
        return False


def _find_bundled_icon() -> Path | None:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    ico = base / "assets" / "cdid_freecam.ico"
    return ico if ico.is_file() else None


def _find_bundled_asset(name: str) -> Path | None:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    p = base / "assets" / name
    return p if p.is_file() else None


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


def _create_shortcut(lnk_path: Path, target: Path, work_dir: Path, icon_path: Path | None) -> None:
    lnk_path.parent.mkdir(parents=True, exist_ok=True)
    esc = lambda p: str(p).replace('"', '""')  # noqa: E731
    icon_line = f'$sc.IconLocation = "{esc(icon_path)}"; ' if icon_path and icon_path.is_file() else ""
    ps_cmd = (
        f'$ws = New-Object -ComObject WScript.Shell; '
        f'$sc = $ws.CreateShortcut("{esc(lnk_path)}"); '
        f'$sc.TargetPath = "{esc(target)}"; '
        f'$sc.WorkingDirectory = "{esc(work_dir)}"; '
        f'$sc.Description = "{APP_DISPLAY_NAME}"; '
        f"{icon_line}$sc.Save()"
    )
    subprocess.run(
        [_powershell_exe(), "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_cmd],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        timeout=15,
        check=False,
    )


def _write_uninstall_registry(
    install_dir: Path,
    exe_path: Path,
    icon_path: Path | None,
    installer_path: Path | None = None,
) -> None:
    if sys.platform != "win32":
        return
    import winreg

    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, UNINSTALL_REG_KEY, 0, winreg.KEY_WRITE) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_DISPLAY_NAME)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, __version__)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, "LixLabs")
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(install_dir))
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, str(icon_path or exe_path))
        winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'"{exe_path}" --uninstall')
        if installer_path is not None:
            winreg.SetValueEx(key, "InstallerPath", 0, winreg.REG_SZ, str(installer_path))
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)
        try:
            size_kb = max(1, exe_path.stat().st_size // 1024)
            winreg.SetValueEx(key, "EstimatedSize", 0, winreg.REG_DWORD, size_kb)
        except OSError:
            pass


def _stop_running_installed_exe(wait_pid: int | None = None) -> None:
    if sys.platform != "win32":
        return
    my_pid = os.getpid()
    if wait_pid and wait_pid != my_pid:
        ps_wait = (
            f"$p = Get-Process -Id {wait_pid} -ErrorAction SilentlyContinue; "
            "if ($p) { $p.WaitForExit(4000) | Out-Null }"
        )
        subprocess.run(
            [_powershell_exe(), "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_wait],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
            timeout=6,
            check=False,
        )
    ps_kill = (
        f"Get-Process -Name 'cdid-freecam-pc' -ErrorAction SilentlyContinue | "
        f"Where-Object {{ $_.Id -ne {my_pid} }} | Stop-Process -Force -ErrorAction SilentlyContinue"
    )
    subprocess.run(
        [_powershell_exe(), "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_kill],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=CREATE_NO_WINDOW,
        timeout=8,
        check=False,
    )
    time.sleep(0.35)


def _update_source_installer(
    src_exe: Path,
    target_exe: Path,
    install_dir: Path,
    source_installer: Path | None,
) -> Path | None:
    candidate = source_installer if source_installer is not None else get_saved_installer_path()
    if candidate is None:
        return None
    try:
        cand_res = candidate.resolve()
        src_res = src_exe.resolve()
        tgt_res = target_exe.resolve()
        dir_res = install_dir.resolve()
    except OSError:
        return None
    if (
        not cand_res.is_file()
        or cand_res.suffix.lower() != ".exe"
        or cand_res == src_res
        or cand_res == tgt_res
        or cand_res.parent == dir_res
    ):
        return None
    for attempt in range(8):
        try:
            shutil.copy2(src_res, cand_res)
            return cand_res
        except OSError:
            if attempt == 7:
                return None
            time.sleep(0.4)
    return None


def perform_install(
    desktop_shortcut: bool = True,
    start_menu: bool = True,
    firewall: bool = True,
    on_progress: Callable[[int, str], None] | None = None,
    wait_pid: int | None = None,
    source_installer: Path | None = None,
) -> Path:
    report = on_progress or (lambda _pct, _msg: None)
    report(10, "Menutup instance lama...")
    _stop_running_installed_exe(wait_pid=wait_pid)

    install_dir = get_install_dir()
    install_dir.mkdir(parents=True, exist_ok=True)
    target_exe = install_dir / INSTALLED_EXE_NAME
    target_ico = install_dir / "cdid_freecam.ico"

    report(30, "Menyalin file aplikasi...")
    src_exe = get_current_exe_path()
    if src_exe != target_exe.resolve():
        for attempt in range(5):
            try:
                shutil.copy2(src_exe, target_exe)
                break
            except OSError:
                if attempt == 4:
                    raise
                time.sleep(0.5)

    updated_installer: Path | None = None
    if source_installer is not None or get_saved_installer_path() is not None:
        report(45, "Memperbarui file installer...")
        updated_installer = _update_source_installer(src_exe, target_exe, install_dir, source_installer)

    installer_to_record: Path | None = None
    if updated_installer is not None:
        installer_to_record = updated_installer
    elif source_installer is not None:
        try:
            cand_res = source_installer.resolve()
            if cand_res.parent != install_dir.resolve() and not _is_temp_path(cand_res):
                installer_to_record = cand_res
        except OSError:
            pass
    else:
        try:
            src_res = src_exe.resolve()
            if src_res.parent != install_dir.resolve() and not _is_temp_path(src_res):
                installer_to_record = src_res
            else:
                installer_to_record = get_saved_installer_path()
        except OSError:
            installer_to_record = get_saved_installer_path()

    bundled_ico = _find_bundled_icon()
    if bundled_ico is not None:
        try:
            shutil.copy2(bundled_ico, target_ico)
        except OSError:
            pass
    icon_for_lnk = target_ico if target_ico.is_file() else target_exe

    report(55, "Membuat shortcut...")
    if start_menu and os.environ.get("APPDATA"):
        sm_lnk = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / f"{APP_DISPLAY_NAME}.lnk"
        _create_shortcut(sm_lnk, target_exe, install_dir, icon_for_lnk)
    if desktop_shortcut:
        desk = Path(os.environ.get("USERPROFILE") or str(Path.home())) / "Desktop" / f"{APP_DISPLAY_NAME}.lnk"
        _create_shortcut(desk, target_exe, install_dir, icon_for_lnk)

    report(75, "Mendaftarkan aplikasi di Windows...")
    _write_uninstall_registry(install_dir, target_exe, icon_for_lnk, installer_path=installer_to_record)

    if firewall:
        report(88, "Mengonfigurasi Firewall LAN...")
        request_firewall_permission()

    report(100, "Instalasi selesai.")
    return target_exe


def _launch_installed_app(exe_path: Path) -> None:
    flags = 0x00000008 | 0x00000200 if sys.platform == "win32" else 0
    subprocess.Popen(
        [str(exe_path)],
        cwd=str(exe_path.parent),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=flags,
        close_fds=True,
    )


def run_installer_ui(
    auto_update: bool = False,
    silent: bool = False,
    wait_pid: int | None = None,
    source_installer: Path | None = None,
) -> int:
    if silent:
        perform_install(
            desktop_shortcut=True,
            start_menu=True,
            firewall=False,
            wait_pid=wait_pid,
            source_installer=source_installer,
        )
        return 0

    import tkinter as tk
    from tkinter import messagebox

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
    danger = "#EF4444"

    root = tk.Tk()
    root.title(f"Installer - {APP_DISPLAY_NAME}")
    ico = _find_bundled_icon()
    if ico is not None:
        try:
            root.iconbitmap(str(ico))
        except Exception:
            pass
    root.configure(bg=bg)
    root.resizable(False, False)

    w, h = 580, 500
    sx = max(0, (root.winfo_screenwidth() - w) // 2)
    sy = max(32, (root.winfo_screenheight() - h) // 2)
    root.geometry(f"{w}x{h}+{sx}+{sy}")
    root.minsize(540, 470)
    _apply_dark_titlebar(root)

    installed_ver = get_installed_version()
    installed_now = get_installed_exe().is_file()
    init_status = (
        f"Terpasang v{installed_ver or __version__} di komputer ini"
        if installed_now
        else "Siap memasang di Windows"
    )
    state = {
        "busy": False,
        "done": False,
        "uninstalled": False,
        "installed": installed_now,
        "installed_ver": installed_ver,
        "pct": 0,
        "status": init_status,
        "status_color": text_sub,
        "target_exe": None,
        "update_info": None,
        "closing": False,
    }

    # Header
    hdr = tk.Frame(root, bg=bg, padx=26, pady=20)
    hdr.pack(fill="x")
    logo_path = _find_bundled_asset("logo_installer.png")
    if logo_path is not None:
        root._logo_img = tk.PhotoImage(file=str(logo_path))  # type: ignore[attr-defined]
        tk.Label(hdr, image=root._logo_img, bg=bg, bd=0).pack(side="left", padx=(0, 14))  # type: ignore[attr-defined]

    tcol = tk.Frame(hdr, bg=bg)
    tcol.pack(side="left")
    tk.Label(tcol, text=APP_DISPLAY_NAME, font=("Segoe UI", 16, "bold"), fg=text_primary, bg=bg).pack(anchor="w")
    tk.Label(
        tcol,
        text=f"LixLabs  |  v{__version__}  |  Web Phone Controller",
        font=("Segoe UI", 9),
        fg=text_sub,
        bg=bg,
    ).pack(anchor="w", pady=(2, 0))

    tk.Frame(root, bg=border, height=1).pack(fill="x", padx=26)

    # Info panel
    body = tk.Frame(root, bg=bg, padx=26, pady=16)

    loc_box = tk.Frame(body, bg=surface, highlightbackground=border, highlightthickness=1, padx=14, pady=10)
    loc_box.pack(fill="x")
    loc_hdr = tk.Frame(loc_box, bg=surface)
    loc_hdr.pack(fill="x")
    tk.Label(loc_hdr, text="LOKASI INSTALASI", font=("Segoe UI", 8, "bold"), fg=text_sub, bg=surface).pack(side="left")
    inst_badge_lbl = tk.Label(
        loc_hdr,
        text=(f"Terpasang v{installed_ver or __version__}" if installed_now else "Belum terpasang"),
        font=("Segoe UI", 8, "bold"),
        fg=(ok if installed_now else text_sub),
        bg=surface,
    )
    inst_badge_lbl.pack(side="right")
    tk.Label(
        loc_box,
        text=str(get_install_dir()),
        font=("Consolas", 8),
        fg=text_primary,
        bg=surface,
        anchor="w",
        justify="left",
        wraplength=490,
    ).pack(fill="x", anchor="w", pady=(3, 0))

    desktop_var = tk.BooleanVar(value=True)
    start_var = tk.BooleanVar(value=True)
    fw_var = tk.BooleanVar(value=True)

    opts = tk.Frame(body, bg=bg, pady=12)
    opts.pack(fill="x")
    for text, var in (
        ("Buat shortcut di Desktop", desktop_var),
        ("Tambahkan ke Start Menu", start_var),
        ("Izinkan Firewall LAN (UDP 5005/5006, TCP 5007/5443)", fw_var),
    ):
        tk.Checkbutton(
            opts,
            text=text,
            variable=var,
            fg=text_primary,
            bg=bg,
            activebackground=bg,
            activeforeground=text_primary,
            selectcolor=surface,
            font=("Segoe UI", 9),
            highlightthickness=0,
            cursor="hand2",
        ).pack(anchor="w", pady=2)

    status_lbl = tk.Label(body, text=state["status"], font=("Segoe UI", 9, "bold"), fg=text_sub, bg=bg, anchor="w")
    status_lbl.pack(fill="x", anchor="w", pady=(6, 6))

    bar_canvas = tk.Canvas(body, height=10, bg=surface, highlightthickness=1, highlightbackground=border)
    bar_canvas.pack(fill="x")
    bar_fill = bar_canvas.create_rectangle(0, 0, 0, 10, fill=cta, outline="")

    # Pack footer BEFORE expanding body so buttons are never clipped at high DPI.
    tk.Frame(root, bg=border, height=1).pack(fill="x", side="bottom")
    foot = tk.Frame(root, bg=surface, padx=26, pady=14)
    foot.pack(fill="x", side="bottom")
    body.pack(fill="both", expand=True)

    def on_progress(pct: int, msg: str) -> None:
        state["pct"] = max(0, min(100, pct))
        state["status"] = msg
        state["status_color"] = ok if pct >= 100 else accent

    def start_install(use_online_update: bool = True) -> None:
        if state["busy"] or state["done"]:
            return
        state["busy"] = True
        primary_btn.configure(state="disabled", text="Memasang...")
        reinstall_btn.configure(state="disabled")
        uninstall_btn.configure(state="disabled")

        def _worker() -> None:
            try:
                upd = state["update_info"]
                if use_online_update and upd is not None and not auto_update:
                    on_progress(5, f"Mengunduh versi terbaru v{upd.version}...")
                    dl_path = download_update(
                        upd,
                        on_progress=lambda got, tot: on_progress(
                            int(5 + (got / max(1, tot)) * 60) if tot else 30,
                            f"Mengunduh v{upd.version}...",
                        ),
                    )
                    on_progress(70, f"Menjalankan updater v{upd.version}...")
                    launch_installer_update(dl_path, source_installer=get_current_exe_path())
                    state["closing"] = True
                    return

                exe = perform_install(
                    desktop_shortcut=desktop_var.get(),
                    start_menu=start_var.get(),
                    firewall=fw_var.get(),
                    on_progress=on_progress,
                    wait_pid=wait_pid,
                    source_installer=source_installer,
                )
                state["target_exe"] = exe
                state["installed"] = True
                state["installed_ver"] = __version__
                state["uninstalled"] = False
                state["done"] = True
                if auto_update:
                    _launch_installed_app(exe)
                    state["closing"] = True
            except Exception as err:
                state["status"] = f"Gagal: {err}"
                state["status_color"] = danger
            finally:
                state["busy"] = False

        threading.Thread(target=_worker, name="fc-installer", daemon=True).start()

    def start_uninstall() -> None:
        if state["busy"] or not state["installed"]:
            return
        confirm = messagebox.askyesno(
            f"Hapus {APP_DISPLAY_NAME}",
            f"Hapus {APP_DISPLAY_NAME} dari komputer ini?",
            parent=root,
        )
        if not confirm:
            return
        state["busy"] = True
        primary_btn.configure(state="disabled")
        reinstall_btn.configure(state="disabled")
        uninstall_btn.configure(state="disabled", text="Menghapus...")

        def _worker() -> None:
            try:
                perform_uninstall(on_progress=on_progress, self_delete=False)
                state["installed"] = False
                state["installed_ver"] = ""
                state["uninstalled"] = True
                state["done"] = False
            except Exception as err:
                state["status"] = f"Gagal menghapus: {err}"
                state["status_color"] = danger
            finally:
                state["busy"] = False

        threading.Thread(target=_worker, name="fc-uninstaller", daemon=True).start()

    def on_primary() -> None:
        if state["done"] and state["target_exe"] is not None:
            _launch_installed_app(state["target_exe"])
            root.destroy()
            return
        start_install(use_online_update=True)

    def on_reinstall() -> None:
        state["done"] = False
        start_install(use_online_update=False)

    def on_close() -> None:
        state["closing"] = True
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)

    uninstall_btn = tk.Button(
        foot,
        text="Hapus",
        command=start_uninstall,
        bg=raised,
        fg="#FCA5A5",
        activebackground=border,
        activeforeground="#FFFFFF",
        disabledforeground="#64748B",
        relief="flat",
        bd=0,
        highlightbackground=border,
        highlightthickness=1,
        font=("Segoe UI", 9, "bold"),
        padx=14,
        pady=9,
        cursor="hand2",
    )

    primary_btn = tk.Button(
        foot,
        text="Update" if auto_update else ("Update" if (installed_now and is_newer(__version__, installed_ver)) else "Install Sekarang"),
        command=on_primary,
        bg=cta,
        fg="#FFFFFF",
        activebackground="#2D7BEF",
        activeforeground="#FFFFFF",
        disabledforeground="#CBD5E1",
        relief="flat",
        bd=0,
        font=("Segoe UI", 9, "bold"),
        padx=18,
        pady=9,
        cursor="hand2",
    )
    primary_btn.pack(side="right")

    reinstall_btn = tk.Button(
        foot,
        text="Install Ulang",
        command=on_reinstall,
        bg=raised,
        fg=text_primary,
        activebackground=border,
        activeforeground=text_primary,
        disabledforeground="#64748B",
        relief="flat",
        bd=0,
        highlightbackground=border,
        highlightthickness=1,
        font=("Segoe UI", 9, "bold"),
        padx=14,
        pady=9,
        cursor="hand2",
    )

    cancel_btn = tk.Button(
        foot,
        text="Tutup",
        command=on_close,
        bg=raised,
        fg=text_sub,
        activebackground=border,
        activeforeground=text_primary,
        relief="flat",
        bd=0,
        highlightbackground=border,
        highlightthickness=1,
        font=("Segoe UI", 9),
        padx=14,
        pady=9,
        cursor="hand2",
    )
    cancel_btn.pack(side="right", padx=(0, 8))

    if installed_now and not auto_update:
        uninstall_btn.pack(side="left")
        reinstall_btn.pack(side="right", padx=(0, 8))

    def _check_online_update() -> None:
        if auto_update:
            return
        info = check_for_update(__version__, timeout=4.0)
        if info is not None and not state["busy"] and not state["done"]:
            state["update_info"] = info
            state["status"] = f"Versi baru v{info.version} tersedia (siap diunduh)"
            state["status_color"] = warn

    threading.Thread(target=_check_online_update, name="fc-inst-check", daemon=True).start()

    def tick() -> None:
        if state["closing"]:
            try:
                root.destroy()
            except Exception:
                pass
            return
        status_lbl.configure(text=state["status"], fg=state["status_color"])
        width = max(1, bar_canvas.winfo_width() or 468)
        bar_canvas.coords(bar_fill, 0, 0, int(width * state["pct"] / 100), 10)
        if state["installed"]:
            inst_badge_lbl.configure(text=f"Terpasang v{state['installed_ver'] or __version__}", fg=ok)
        else:
            inst_badge_lbl.configure(text="Belum terpasang", fg=text_sub)
        if state["done"]:
            primary_btn.configure(text="Buka Aplikasi", state="normal", bg=ok)
            reinstall_btn.pack_forget()
            uninstall_btn.pack_forget()
            cancel_btn.configure(text="Selesai")
        elif not state["busy"]:
            uninstall_btn.configure(text="Hapus", state="normal")
            reinstall_btn.configure(text="Install Ulang", state="normal")
            primary_btn.configure(state="normal", bg=cta)
            if state["installed"] and not auto_update:
                if not uninstall_btn.winfo_ismapped():
                    uninstall_btn.pack(side="left")
                if not reinstall_btn.winfo_ismapped():
                    reinstall_btn.pack(side="right", padx=(0, 8))
            else:
                uninstall_btn.pack_forget()
                reinstall_btn.pack_forget()
            if state["update_info"] is not None:
                primary_btn.configure(text=f"Update v{state['update_info'].version}")
            elif state["installed"] and is_newer(__version__, state["installed_ver"]):
                primary_btn.configure(text=f"Update v{__version__}")
            else:
                primary_btn.configure(text="Install Sekarang")
        root.after(100, tick)

    if auto_update:
        root.after(200, lambda: start_install(use_online_update=False))

    tick()
    root.mainloop()
    return 0


def run_uninstaller_ui() -> int:
    import tkinter as tk
    from tkinter import messagebox
    from tkinter import messagebox

    root = tk.Tk()
    root.withdraw()
    confirm = messagebox.askyesno(
        f"Uninstall {APP_DISPLAY_NAME}",
        f"Hapus {APP_DISPLAY_NAME} dari komputer ini?",
    )
    if not confirm:
        root.destroy()
        return 0

    perform_uninstall(self_delete=True)
    root.destroy()
    return 0
