"""DPI-aware Win32 GDI Roblox window capture with pure-stdlib PNG encoding."""

from __future__ import annotations

import os
import struct
import sys
import zlib
from datetime import datetime
from pathlib import Path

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
    user_profile = os.environ.get("USERPROFILE") or str(Path.home())
    return Path(user_profile) / "Pictures" / "CDID Freecam"


def capture_roblox_photo(aspect: str = "16:9", out_dir: Path | None = None) -> Path | None:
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
        gdi32.SelectObject(mem_dc, old_bmp)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(0, screen_dc)


def capture_roblox_preview_jpeg(max_width: int = 640, quality: int = 60) -> tuple[bytes, str] | None:
    """Capture and downscale the Roblox window into JPEG bytes for live phone viewfinder preview."""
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
        gdi32.SelectObject(mem_dc, old_bmp)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(0, screen_dc)
