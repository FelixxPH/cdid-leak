"""DPI-aware Win32 GDI Roblox window capture with pure-stdlib PNG encoding."""

from __future__ import annotations

import os
import struct
import sys
import threading
import zlib
from datetime import datetime
from pathlib import Path

_gdiplus_lock = threading.Lock()
_gdiplus_state: dict[str, object] = {"ready": False, "failed": False, "token": 0}


def _init_gdiplus() -> tuple[object, object, object] | None:
    """Lazily initialize Win32 GDI+ once with explicit 64-bit safe ctypes signatures."""
    if sys.platform != "win32":
        return None
    with _gdiplus_lock:
        if _gdiplus_state["failed"]:
            return None
        import ctypes
        from ctypes import wintypes

        class _GdiplusStartupInput(ctypes.Structure):
            _fields_ = [
                ("GdiplusVersion", wintypes.UINT),
                ("DebugEventCallback", ctypes.c_void_p),
                ("SuppressBackgroundThread", wintypes.BOOL),
                ("SuppressExternalCodecs", wintypes.BOOL),
            ]

        class _GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", wintypes.DWORD),
                ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8),
            ]

        class _EncoderParameter(ctypes.Structure):
            _fields_ = [
                ("Guid", _GUID),
                ("NumberOfValues", wintypes.ULONG),
                ("Type", wintypes.ULONG),
                ("Value", ctypes.c_void_p),
            ]

        class _EncoderParameters(ctypes.Structure):
            _fields_ = [
                ("Count", wintypes.UINT),
                ("Parameter", _EncoderParameter * 1),
            ]

        if _gdiplus_state["ready"]:
            return (
                _gdiplus_state["gdiplus"],
                _gdiplus_state["ole32"],
                _gdiplus_state["kernel32"],
            )

        try:
            gdiplus = ctypes.WinDLL("gdiplus")
            ole32 = ctypes.WinDLL("ole32")
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

            gdiplus.GdiplusStartup.argtypes = [
                ctypes.POINTER(ctypes.c_size_t),
                ctypes.POINTER(_GdiplusStartupInput),
                ctypes.c_void_p,
            ]
            gdiplus.GdiplusStartup.restype = ctypes.c_int

            gdiplus.GdipCreateBitmapFromHBITMAP.argtypes = [
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_void_p),
            ]
            gdiplus.GdipCreateBitmapFromHBITMAP.restype = ctypes.c_int

            gdiplus.GdipSaveImageToStream.argtypes = [
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.POINTER(_GUID),
                ctypes.POINTER(_EncoderParameters),
            ]
            gdiplus.GdipSaveImageToStream.restype = ctypes.c_int

            gdiplus.GdipDisposeImage.argtypes = [ctypes.c_void_p]
            gdiplus.GdipDisposeImage.restype = ctypes.c_int

            ole32.CreateStreamOnHGlobal.argtypes = [
                ctypes.c_void_p,
                wintypes.BOOL,
                ctypes.POINTER(ctypes.c_void_p),
            ]
            ole32.CreateStreamOnHGlobal.restype = ctypes.c_long

            ole32.GetHGlobalFromStream.argtypes = [
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_void_p),
            ]
            ole32.GetHGlobalFromStream.restype = ctypes.c_long

            kernel32.GlobalSize.argtypes = [ctypes.c_void_p]
            kernel32.GlobalSize.restype = ctypes.c_size_t

            kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
            kernel32.GlobalLock.restype = ctypes.c_void_p

            kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
            kernel32.GlobalUnlock.restype = wintypes.BOOL

            token = ctypes.c_size_t(0)
            startup = _GdiplusStartupInput(1, None, False, False)
            status = gdiplus.GdiplusStartup(ctypes.byref(token), ctypes.byref(startup), None)
            if status != 0:
                _gdiplus_state["failed"] = True
                return None

            _gdiplus_state["ready"] = True
            _gdiplus_state["token"] = token.value
            _gdiplus_state["gdiplus"] = gdiplus
            _gdiplus_state["ole32"] = ole32
            _gdiplus_state["kernel32"] = kernel32
            _gdiplus_state["guid_cls"] = _GUID
            _gdiplus_state["enc_param_cls"] = _EncoderParameter
            _gdiplus_state["enc_params_cls"] = _EncoderParameters
            _gdiplus_state["jpeg_clsid"] = _GUID(
                0x557CF401,
                0x1A04,
                0x11D3,
                (ctypes.c_ubyte * 8)(0x9A, 0x73, 0x00, 0x00, 0xF8, 0x1E, 0xF3, 0x2E),
            )
            _gdiplus_state["quality_guid"] = _GUID(
                0x1D5BE4B5,
                0xFA4A,
                0x452D,
                (ctypes.c_ubyte * 8)(0x9C, 0xDD, 0x5D, 0xB3, 0x51, 0x05, 0xE7, 0xEB),
            )
            return (gdiplus, ole32, kernel32)
        except OSError:
            _gdiplus_state["failed"] = True
            return None


def _encode_hbitmap_jpeg_gdiplus(hbitmap: int, quality: int = 62) -> bytes | None:
    """Encode an HBITMAP to JPEG bytes using native Win32 GDI+ with zero third-party deps."""
    if not hbitmap or sys.platform != "win32":
        return None
    mods = _init_gdiplus()
    if mods is None:
        return None

    import ctypes
    from ctypes import wintypes

    gdiplus, ole32, kernel32 = mods
    jpeg_clsid = _gdiplus_state["jpeg_clsid"]
    quality_guid = _gdiplus_state["quality_guid"]
    enc_params_cls = _gdiplus_state["enc_params_cls"]

    stream_ptr = ctypes.c_void_p()
    gp_bmp = ctypes.c_void_p()
    try:
        if ole32.CreateStreamOnHGlobal(None, True, ctypes.byref(stream_ptr)) != 0 or not stream_ptr.value:
            return None
        if gdiplus.GdipCreateBitmapFromHBITMAP(ctypes.c_void_p(hbitmap), None, ctypes.byref(gp_bmp)) != 0 or not gp_bmp.value:
            return None

        q_val = wintypes.ULONG(max(10, min(95, int(quality))))
        enc_params = enc_params_cls()
        enc_params.Count = 1
        enc_params.Parameter[0].Guid = quality_guid
        enc_params.Parameter[0].NumberOfValues = 1
        enc_params.Parameter[0].Type = 4  # EncoderParameterValueTypeLong
        enc_params.Parameter[0].Value = ctypes.cast(ctypes.byref(q_val), ctypes.c_void_p)

        if gdiplus.GdipSaveImageToStream(gp_bmp, stream_ptr, ctypes.byref(jpeg_clsid), ctypes.byref(enc_params)) != 0:
            return None

        hglobal = ctypes.c_void_p()
        if ole32.GetHGlobalFromStream(stream_ptr, ctypes.byref(hglobal)) != 0 or not hglobal.value:
            return None

        size = int(kernel32.GlobalSize(hglobal))
        if size <= 0:
            return None

        ptr = kernel32.GlobalLock(hglobal)
        if not ptr:
            return None
        try:
            return ctypes.string_at(ptr, size)
        finally:
            kernel32.GlobalUnlock(hglobal)
    finally:
        if gp_bmp.value:
            gdiplus.GdipDisposeImage(gp_bmp)
        if stream_ptr.value:
            # COM IUnknown::Release is vtable slot 2.
            vtable = ctypes.cast(stream_ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            release_fn = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])
            release_fn(stream_ptr)

ALLOWED_ASPECTS: dict[str, tuple[int, int]] = {
    "16:9": (16, 9),
    "9:16": (9, 16),
    "4:3": (4, 3),
    "1:1": (1, 1),
    "21:9": (21, 9),
}


def compute_crop_box(width: int, height: int, aspect: str) -> tuple[int, int, int, int]:
    """Return centered (x0, y0, crop_w, crop_h) fitting aspect ratio inside width x height."""
    if width <= 0 or height <= 0:
        raise ValueError("Invalid capture dimensions")
    ar_w, ar_h = ALLOWED_ASPECTS.get(aspect, (16, 9))
    target_ratio = ar_w / ar_h
    src_ratio = width / height

    if src_ratio > target_ratio:
        crop_h = height
        crop_w = max(1, int(round(height * target_ratio)))
    else:
        crop_w = width
        crop_h = max(1, int(round(width / target_ratio)))

    crop_w = min(crop_w, width)
    crop_h = min(crop_h, height)
    x0 = (width - crop_w) // 2
    y0 = (height - crop_h) // 2
    return (x0, y0, crop_w, crop_h)


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def encode_png_rgb(width: int, height: int, rgb_bytes: bytes, compress_level: int = 6) -> bytes:
    """Encode packed 24-bit RGB bytes (width * height * 3) into PNG without external libraries."""
    stride = width * 3
    if len(rgb_bytes) != stride * height:
        raise ValueError("RGB buffer length mismatch")

    raw = bytearray((stride + 1) * height)
    dst = 0
    for y in range(height):
        raw[dst] = 0
        dst += 1
        src = y * stride
        raw[dst : dst + stride] = rgb_bytes[src : src + stride]
        dst += stride

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=compress_level)
    return b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", idat) + _png_chunk(b"IEND", b"")


def _default_output_dir() -> Path:
    if sys.platform == "win32":
        user_profile = os.environ.get("USERPROFILE") or str(Path.home())
        return Path(user_profile) / "Pictures" / "CDID Freecam"
    return Path.home() / "Pictures" / "CDID Freecam"


def _capture_macos_photo(aspect: str, out_dir: Path | None = None) -> Path | None:
    import subprocess

    target_dir = out_dir or _default_output_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    ratio_tag = aspect.replace(":", "x")
    path = target_dir / f"CDID_{stamp}_{ratio_tag}.png"
    counter = 1
    while path.exists():
        path = target_dir / f"CDID_{stamp}_{ratio_tag}_{counter}.png"
        counter += 1
    try:
        proc = subprocess.run(
            ["screencapture", "-x", "-t", "png", str(path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=False,
        )
        return path if proc.returncode == 0 and path.is_file() else None
    except (OSError, subprocess.SubprocessError):
        return None


def _capture_macos_preview(max_width: int = 640, quality: int = 62) -> tuple[bytes, str] | None:
    import subprocess
    import tempfile

    fd, tmp_name = tempfile.mkstemp(prefix="cdid_vf_", suffix=".jpg")
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        cap = subprocess.run(
            ["screencapture", "-x", "-t", "jpg", str(tmp_path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=3,
            check=False,
        )
        if cap.returncode != 0 or not tmp_path.is_file():
            return None
        subprocess.run(
            ["sips", "-Z", str(max(320, int(max_width))), "-s", "formatOptions", str(max(20, min(90, int(quality)))), str(tmp_path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=3,
            check=False,
        )
        data = tmp_path.read_bytes()
        return (data, "image/jpeg") if data else None
    except (OSError, subprocess.SubprocessError):
        return None
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass


def _capture_linux_file(path: Path, is_jpeg: bool = False) -> bool:
    import shutil
    import subprocess

    commands: list[list[str]] = []
    if shutil.which("grim"):
        cmd = ["grim"]
        if is_jpeg:
            cmd.extend(["-t", "jpeg", "-q", "65"])
        cmd.append(str(path))
        commands.append(cmd)
    if shutil.which("scrot"):
        commands.append(["scrot", "-o", str(path)])
    if shutil.which("import"):
        commands.append(["import", "-window", "root", str(path)])
    for cmd in commands:
        try:
            proc = subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=4,
                check=False,
            )
            if proc.returncode == 0 and path.is_file() and path.stat().st_size > 0:
                return True
        except (OSError, subprocess.SubprocessError):
            continue
    return False


def _capture_linux_photo(aspect: str, out_dir: Path | None = None) -> Path | None:
    target_dir = out_dir or _default_output_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    ratio_tag = aspect.replace(":", "x")
    path = target_dir / f"CDID_{stamp}_{ratio_tag}.png"
    counter = 1
    while path.exists():
        path = target_dir / f"CDID_{stamp}_{ratio_tag}_{counter}.png"
        counter += 1
    return path if _capture_linux_file(path, is_jpeg=False) else None


def _capture_linux_preview() -> tuple[bytes, str] | None:
    import tempfile

    fd, tmp_name = tempfile.mkstemp(prefix="cdid_vf_", suffix=".jpg")
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        if _capture_linux_file(tmp_path, is_jpeg=True):
            data = tmp_path.read_bytes()
            if data:
                return (data, "image/jpeg")
        return None
    except OSError:
        return None
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass


def capture_roblox_photo(aspect: str = "16:9", out_dir: Path | None = None) -> Path | None:
    if sys.platform == "darwin":
        return _capture_macos_photo(aspect, out_dir)
    if sys.platform.startswith("linux"):
        return _capture_linux_photo(aspect, out_dir)
    if sys.platform != "win32":
        return None
    if aspect not in ALLOWED_ASPECTS:
        aspect = "16:9"

    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None

    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None

    src_x = rect.left
    src_y = rect.top
    src_w = rect.right - rect.left
    src_h = rect.bottom - rect.top
    if src_w < 16 or src_h < 16:
        return None

    crop_x, crop_y, crop_w, crop_h = compute_crop_box(src_w, src_h, aspect)
    cap_x = src_x + crop_x
    cap_y = src_y + crop_y

    screen_dc = user32.GetDC(0)
    if not screen_dc:
        return None
    mem_dc = gdi32.CreateCompatibleDC(screen_dc)
    bmp = gdi32.CreateCompatibleBitmap(screen_dc, crop_w, crop_h)
    if not mem_dc or not bmp:
        if bmp:
            gdi32.DeleteObject(bmp)
        if mem_dc:
            gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(0, screen_dc)
        return None

    old_bmp = gdi32.SelectObject(mem_dc, bmp)
    try:
        SRCCOPY = 0x00CC0020
        if not gdi32.BitBlt(mem_dc, 0, 0, crop_w, crop_h, screen_dc, cap_x, cap_y, SRCCOPY):
            return None

        class _BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", wintypes.DWORD),
                ("biWidth", ctypes.c_long),
                ("biHeight", ctypes.c_long),
                ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", ctypes.c_long),
                ("biYPelsPerMeter", ctypes.c_long),
                ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD),
            ]

        class _BITMAPINFO(ctypes.Structure):
            _fields_ = [
                ("bmiHeader", _BITMAPINFOHEADER),
                ("bmiColors", wintypes.DWORD * 3),
            ]

        bmi = _BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = crop_w
        # Negative height requests a top-down DIB matching PNG row order.
        bmi.bmiHeader.biHeight = -crop_h
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = 0

        buf = ctypes.create_string_buffer(crop_w * crop_h * 4)
        lines = gdi32.GetDIBits(mem_dc, bmp, 0, crop_h, buf, ctypes.byref(bmi), 0)
        if lines != crop_h:
            return None

        bgra = memoryview(buf.raw)
        rgb = bytearray(crop_w * crop_h * 3)
        rgb[0::3] = bgra[2::4]
        rgb[1::3] = bgra[1::4]
        rgb[2::3] = bgra[0::4]

        png_data = encode_png_rgb(crop_w, crop_h, bytes(rgb))
        target_dir = out_dir or _default_output_dir()
        target_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        ratio_tag = aspect.replace(":", "x")
        path = target_dir / f"CDID_{stamp}_{ratio_tag}.png"
        counter = 1
        while path.exists():
            path = target_dir / f"CDID_{stamp}_{ratio_tag}_{counter}.png"
            counter += 1
        path.write_bytes(png_data)
        return path
    finally:
        if old_bmp:
            gdi32.SelectObject(mem_dc, old_bmp)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(0, screen_dc)


def capture_roblox_preview_jpeg(max_width: int = 640, quality: int = 62) -> tuple[bytes, str] | None:
    """Capture and downscale the Roblox window into JPEG bytes for live phone viewfinder preview."""
    if sys.platform == "darwin":
        return _capture_macos_preview(max_width=max_width, quality=quality)
    if sys.platform.startswith("linux"):
        return _capture_linux_preview()
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    from .window_focus import find_roblox_hwnd

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

    hwnd = find_roblox_hwnd()
    if not hwnd:
        return None

    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    src_w = rect.right - rect.left
    src_h = rect.bottom - rect.top
    if src_w < 32 or src_h < 32:
        return None

    scale = min(1.0, max_width / float(src_w))
    dst_w = max(1, int(round(src_w * scale)))
    dst_h = max(1, int(round(src_h * scale)))

    screen_dc = user32.GetDC(0)
    if not screen_dc:
        return None
    mem_dc = gdi32.CreateCompatibleDC(screen_dc)
    bmp = gdi32.CreateCompatibleBitmap(screen_dc, dst_w, dst_h)
    if not mem_dc or not bmp:
        if bmp:
            gdi32.DeleteObject(bmp)
        if mem_dc:
            gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(0, screen_dc)
        return None

    old_bmp = gdi32.SelectObject(mem_dc, bmp)
    try:
        gdi32.SetStretchBltMode(mem_dc, 3)  # COLORONCOLOR (fast for live preview)
        SRCCOPY = 0x00CC0020
        if not gdi32.StretchBlt(
            mem_dc,
            0,
            0,
            dst_w,
            dst_h,
            screen_dc,
            rect.left,
            rect.top,
            src_w,
            src_h,
            SRCCOPY,
        ):
            return None

        # Fast path: encode directly via native Win32 GDI+ JPEG encoder.
        gdi32.SelectObject(mem_dc, old_bmp)
        old_bmp = 0
        jpeg_bytes = _encode_hbitmap_jpeg_gdiplus(int(bmp), quality=quality)
        if jpeg_bytes:
            return (jpeg_bytes, "image/jpeg")
        old_bmp = gdi32.SelectObject(mem_dc, bmp)

        class _BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", wintypes.DWORD),
                ("biWidth", ctypes.c_long),
                ("biHeight", ctypes.c_long),
                ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", ctypes.c_long),
                ("biYPelsPerMeter", ctypes.c_long),
                ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD),
            ]

        class _BITMAPINFO(ctypes.Structure):
            _fields_ = [
                ("bmiHeader", _BITMAPINFOHEADER),
                ("bmiColors", wintypes.DWORD * 3),
            ]

        bmi = _BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = dst_w
        bmi.bmiHeader.biHeight = -dst_h
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = 0

        buf = ctypes.create_string_buffer(dst_w * dst_h * 4)
        if gdi32.GetDIBits(mem_dc, bmp, 0, dst_h, buf, ctypes.byref(bmi), 0) != dst_h:
            return None

        bgra = memoryview(buf.raw)
        rgb = bytearray(dst_w * dst_h * 3)
        rgb[0::3] = bgra[2::4]
        rgb[1::3] = bgra[1::4]
        rgb[2::3] = bgra[0::4]
        return (encode_png_rgb(dst_w, dst_h, bytes(rgb), compress_level=1), "image/png")
    finally:
        if old_bmp:
            gdi32.SelectObject(mem_dc, old_bmp)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(0, screen_dc)


def classify_roblox_ui_rgb(width: int, height: int, rgb: bytes) -> str:
    """Classify Roblox CDID UI state: 'menu_open', 'freecam_off', 'freecam_on', or 'unknown'."""
    if width < 64 or height < 48 or len(rgb) < width * height * 3:
        return "unknown"

    stride = width * 3

    def px(x: int, y: int) -> tuple[int, int, int]:
        i = y * stride + x * 3
        return (rgb[i], rgb[i + 1], rgb[i + 2])

    # 1. Menu open: dark left sidebar + signature blue Keluar/Leave button bar.
    x0_s, x1_s = max(1, int(0.015 * width)), max(2, int(0.22 * width))
    y0_s, y1_s = int(0.22 * height), int(0.80 * height)
    dark_cnt = tot_s = 0
    for y in range(y0_s, y1_s, 3):
        for x in range(x0_s, x1_s, 3):
            r, g, b = px(x, y)
            tot_s += 1
            if r < 42 and g < 42 and b < 50:
                dark_cnt += 1
    dark_sidebar = dark_cnt / max(1, tot_s)

    blue_rows = 0
    for y in range(int(0.81 * height), int(0.94 * height)):
        b_cnt = t_cnt = 0
        for x in range(int(0.02 * width), int(0.22 * width), 2):
            r, g, b = px(x, y)
            t_cnt += 1
            if b > 95 and (b - r) > 32 and b > g + 12:
                b_cnt += 1
        if (b_cnt / max(1, t_cnt)) >= 0.45:
            blue_rows += 1

    if dark_sidebar >= 0.68 and blue_rows >= max(2, int(0.015 * height)):
        return "menu_open"

    # 2. Freecam off: structural CDID HUD boxes (money bar border + text + left icons + clock pill).
    money_edge_hits = 0
    for y in range(int(0.66 * height), int(0.77 * height)):
        edge_cnt = dark_in = t_cnt = 0
        y_in = min(height - 1, y + max(2, int(0.014 * height)))
        for x in range(int(0.015 * width), int(0.17 * width), 2):
            r, g, b = px(x, y)
            ri, gi, bi = px(x, y_in)
            t_cnt += 1
            lum = (r + g + b) // 3
            lum_in = (ri + gi + bi) // 3
            if lum >= 145 and abs(r - g) < 28 and abs(g - b) < 28 and (lum - lum_in) >= 100:
                edge_cnt += 1
            if ri < 45 and gi < 45 and bi < 50:
                dark_in += 1
        if (edge_cnt / max(1, t_cnt)) >= 0.50 and (dark_in / max(1, t_cnt)) >= 0.55:
            money_edge_hits += 1

    m_white = m_dark = m_tot = 0
    for y in range(int(0.688 * height), int(0.736 * height)):
        for x in range(int(0.012 * width), int(0.172 * width), 2):
            r, g, b = px(x, y)
            m_tot += 1
            if r > 175 and g > 175 and b > 175 and abs(r - b) < 28:
                m_white += 1
            elif r < 42 and g < 42 and b < 48:
                m_dark += 1
    m_white_r = m_white / max(1, m_tot)
    m_dark_r = m_dark / max(1, m_tot)

    ic_white = ic_dark = ic_tot = 0
    for y in range(int(0.385 * height), int(0.67 * height), 2):
        for x in range(int(0.008 * width), int(0.056 * width)):
            r, g, b = px(x, y)
            ic_tot += 1
            if r > 175 and g > 175 and b > 175 and abs(r - b) < 28:
                ic_white += 1
            elif r < 45 and g < 45 and b < 50:
                ic_dark += 1
    ic_white_r = ic_white / max(1, ic_tot)
    ic_dark_r = ic_dark / max(1, ic_tot)

    clk_white = clk_dark = clk_tot = 0
    for y in range(int(0.045 * height), int(0.10 * height)):
        for x in range(int(0.938 * width), int(0.986 * width)):
            r, g, b = px(x, y)
            clk_tot += 1
            if r > 165 and g > 165 and b > 165 and abs(r - b) < 28:
                clk_white += 1
            elif r < 42 and g < 42 and b < 48:
                clk_dark += 1
    clk_white_r = clk_white / max(1, clk_tot)
    clk_dark_r = clk_dark / max(1, clk_tot)

    hud_score = 0
    if money_edge_hits >= 1:
        hud_score += 2
    if m_white_r >= 0.04 and m_dark_r >= 0.55:
        hud_score += 2
    if ic_white_r >= 0.05 and ic_dark_r >= 0.30:
        hud_score += 1
    if clk_white_r >= 0.015 and clk_dark_r >= 0.45:
        hud_score += 1

    return "freecam_off" if hud_score >= 3 else "freecam_on"


def capture_roblox_rgb(max_width: int = 128) -> tuple[int, int, bytes] | None:
    """Capture a small downscaled RGB frame of the Roblox window on Windows."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    from .window_focus import find_roblox_hwnd

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

    hwnd = find_roblox_hwnd()
    if not hwnd:
        return None

    client_rect = wintypes.RECT()
    origin = wintypes.POINT(0, 0)
    if (
        user32.GetClientRect(hwnd, ctypes.byref(client_rect))
        and user32.ClientToScreen(hwnd, ctypes.byref(origin))
        and client_rect.right >= 64
        and client_rect.bottom >= 48
    ):
        cap_x, cap_y = int(origin.x), int(origin.y)
        src_w, src_h = int(client_rect.right), int(client_rect.bottom)
    else:
        rect = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return None
        cap_x, cap_y = int(rect.left), int(rect.top)
        src_w = rect.right - rect.left
        src_h = rect.bottom - rect.top
    if src_w < 64 or src_h < 48:
        return None

    scale = min(1.0, max_width / float(src_w))
    dst_w = max(64, int(round(src_w * scale)))
    dst_h = max(48, int(round(src_h * scale)))

    screen_dc = user32.GetDC(0)
    if not screen_dc:
        return None
    mem_dc = gdi32.CreateCompatibleDC(screen_dc)
    bmp = gdi32.CreateCompatibleBitmap(screen_dc, dst_w, dst_h)
    if not mem_dc or not bmp:
        if bmp:
            gdi32.DeleteObject(bmp)
        if mem_dc:
            gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(0, screen_dc)
        return None

    old_bmp = gdi32.SelectObject(mem_dc, bmp)
    try:
        gdi32.SetStretchBltMode(mem_dc, 3)  # COLORONCOLOR
        SRCCOPY = 0x00CC0020
        if not gdi32.StretchBlt(mem_dc, 0, 0, dst_w, dst_h, screen_dc, cap_x, cap_y, src_w, src_h, SRCCOPY):
            return None

        class _BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", wintypes.DWORD),
                ("biWidth", ctypes.c_long),
                ("biHeight", ctypes.c_long),
                ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", ctypes.c_long),
                ("biYPelsPerMeter", ctypes.c_long),
                ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD),
            ]

        class _BITMAPINFO(ctypes.Structure):
            _fields_ = [
                ("bmiHeader", _BITMAPINFOHEADER),
                ("bmiColors", wintypes.DWORD * 3),
            ]

        bmi = _BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = dst_w
        bmi.bmiHeader.biHeight = -dst_h
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = 0

        buf = ctypes.create_string_buffer(dst_w * dst_h * 4)
        if gdi32.GetDIBits(mem_dc, bmp, 0, dst_h, buf, ctypes.byref(bmi), 0) != dst_h:
            return None

        bgra = memoryview(buf.raw)
        rgb = bytearray(dst_w * dst_h * 3)
        rgb[0::3] = bgra[2::4]
        rgb[1::3] = bgra[1::4]
        rgb[2::3] = bgra[0::4]
        return (dst_w, dst_h, bytes(rgb))
    finally:
        if old_bmp:
            gdi32.SelectObject(mem_dc, old_bmp)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(0, screen_dc)


def capture_roblox_ui_state(max_width: int = 320) -> str:
    """Capture a small frame of Roblox on Windows and return its classified UI state."""
    frame = capture_roblox_rgb(max_width)
    if frame is None:
        return "unknown"
    dst_w, dst_h, rgb = frame
    return classify_roblox_ui_rgb(dst_w, dst_h, rgb)


def detect_recording_rgb(width: int, height: int, rgb: bytes) -> bool:
    """Detect Xbox Game Bar recording widget in the top-right corner of the Roblox window.

    Verified against 1920x1128 capture:
      - Bright red Stop button around x=0.811..0.835, y=0.124..0.167
      - Dark charcoal bar extending right of the Stop button with white timer digits
    """
    if width < 64 or height < 48 or len(rgb) < width * height * 3:
        return False

    stride = width * 3

    def px(x: int, y: int) -> tuple[int, int, int]:
        i = y * stride + x * 3
        return (rgb[i], rgb[i + 1], rgb[i + 2])

    x0 = max(0, int(0.74 * width))
    x1 = min(width, int(0.99 * width))
    y0 = max(0, int(0.06 * height))
    y1 = min(height, int(0.24 * height))

    red_xs: list[int] = []
    red_ys: list[int] = []
    for y in range(y0, y1):
        for x in range(x0, x1):
            r, g, b = px(x, y)
            if r >= 175 and g <= 75 and b <= 75 and (r - max(g, b)) >= 100:
                red_xs.append(x)
                red_ys.append(y)

    # Require a compact cluster of red pixels proportional to the downscaled frame size.
    min_red = max(4, int(round((width * height) * 0.00020)))
    if len(red_xs) < min_red:
        return False

    cx = sum(red_xs) // len(red_xs)
    cy = sum(red_ys) // len(red_ys)

    # Verify dark charcoal widget bar & white timer text to the right of the red stop button.
    bx0 = min(width - 1, cx + max(2, int(0.020 * width)))
    bx1 = min(width, cx + max(6, int(0.115 * width)))
    by0 = max(0, cy - max(2, int(0.024 * height)))
    by1 = min(height, cy + max(2, int(0.024 * height)))
    if bx1 <= bx0 or by1 <= by0:
        return False

    dark = white = total = 0
    for y in range(by0, by1):
        for x in range(bx0, bx1):
            r, g, b = px(x, y)
            total += 1
            if r < 62 and g < 62 and b < 68:
                dark += 1
            elif r >= 120 and g >= 120 and b >= 120 and abs(r - b) < 32:
                white += 1

    if total == 0:
        return False
    dark_ratio = dark / total
    white_ratio = white / total
    return dark_ratio >= 0.50 and white_ratio >= 0.012


def capture_roblox_recording(max_width: int = 320) -> bool | None:
    """Capture a small frame of Roblox and detect whether the Game Bar recording bar is visible."""
    frame = capture_roblox_rgb(max_width)
    if frame is None:
        return None
    dst_w, dst_h, rgb = frame
    return detect_recording_rgb(dst_w, dst_h, rgb)
