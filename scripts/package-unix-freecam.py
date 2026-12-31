"""Package zero-dependency macOS (.zip) and Linux (.tar.gz) bundles for CDID Freecam Studio."""

from __future__ import annotations

import io
import tarfile
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "apps" / "pc-receiver"
DOWNLOADS_DIR = ROOT_DIR / "downloads"

MACOS_ROOT = "CDID-Freecam-macOS"
LINUX_ROOT = "cdid-freecam-linux"

MACOS_LAUNCHER = """#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 belum terpasang. Install via Xcode Command Line Tools atau https://python.org"
  exit 1
fi

if python3 -c "import tkinter" >/dev/null 2>&1; then
  exec python3 main.py --run-portable "$@"
else
  echo "Tkinter tidak tersedia, menjalankan mode headless..."
  exec python3 main.py --run-portable --headless "$@"
fi
"""

MACOS_INSTALLER = """#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_SUPPORT="$HOME/Library/Application Support/CDIDFreecam/app"
APP_BUNDLE="$HOME/Applications/CDID Freecam Studio.app"

mkdir -p "$APP_SUPPORT" "$APP_BUNDLE/Contents/MacOS"
rm -rf "$APP_SUPPORT/freecam_receiver" "$APP_SUPPORT/web_ui" "$APP_SUPPORT/assets"
cp "$SCRIPT_DIR/main.py" "$APP_SUPPORT/main.py"
cp -R "$SCRIPT_DIR/freecam_receiver" "$APP_SUPPORT/freecam_receiver"
cp -R "$SCRIPT_DIR/web_ui" "$APP_SUPPORT/web_ui"
cp -R "$SCRIPT_DIR/assets" "$APP_SUPPORT/assets"

cat > "$APP_BUNDLE/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key>
  <string>CDID Freecam Studio</string>
  <key>CFBundleDisplayName</key>
  <string>CDID Freecam Studio</string>
  <key>CFBundleIdentifier</key>
  <string>id.lixlabs.cdid-freecam</string>
  <key>CFBundleVersion</key>
  <string>3.1.1</string>
  <key>CFBundleExecutable</key>
  <string>cdid-freecam</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>LSMinimumSystemVersion</key>
  <string>12.0</string>
</dict>
</plist>
PLIST

cat > "$APP_BUNDLE/Contents/MacOS/cdid-freecam" <<'EXEC'
#!/usr/bin/env bash
cd "$HOME/Library/Application Support/CDIDFreecam/app"
if python3 -c "import tkinter" >/dev/null 2>&1; then
  exec python3 main.py --run-portable "$@"
else
  exec python3 main.py --run-portable --headless "$@"
fi
EXEC

chmod 755 "$APP_BUNDLE/Contents/MacOS/cdid-freecam"
echo "Terpasang di: $APP_BUNDLE"
echo "Buka System Settings -> Privacy & Security -> Accessibility lalu izinkan Terminal / Python."
"""

MACOS_README = """CDID Freecam Studio untuk macOS (Apple Silicon & Intel)

Cara menjalankan langsung:
1. Ekstrak folder CDID-Freecam-macOS.
2. Klik kanan "Start CDID Freecam.command" -> Open.
3. Izinkan Aksesibilitas untuk Terminal/Python agar kontrol mouse dan keyboard bisa masuk ke Roblox.

Install sebagai aplikasi di ~/Applications:
  bash install-macos.sh

Persyaratan:
- macOS 12 atau lebih baru
- Python 3 (bawaan Xcode Command Line Tools atau python.org)
- openssl (bawaan macOS) untuk HTTPS gyroscope lokal
"""

LINUX_LAUNCHER = """#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 belum terpasang."
  exit 1
fi

if ! command -v xdotool >/dev/null 2>&1 && ! command -v ydotool >/dev/null 2>&1; then
  echo "Peringatan: xdotool (X11) atau ydotool (Wayland) belum terpasang. Input kamera tidak akan terkirim."
fi

if python3 -c "import tkinter" >/dev/null 2>&1 && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
  exec python3 main.py --run-portable "$@"
else
  exec python3 main.py --run-portable --headless "$@"
fi
"""

LINUX_INSTALLER = """#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$HOME/.local/share/cdid-freecam/app"
BIN_DIR="$HOME/.local/bin"
DESKTOP_DIR="$HOME/.local/share/applications"

mkdir -p "$APP_DIR" "$BIN_DIR" "$DESKTOP_DIR"
rm -rf "$APP_DIR/freecam_receiver" "$APP_DIR/web_ui" "$APP_DIR/assets"
cp "$SCRIPT_DIR/main.py" "$APP_DIR/main.py"
cp -R "$SCRIPT_DIR/freecam_receiver" "$APP_DIR/freecam_receiver"
cp -R "$SCRIPT_DIR/web_ui" "$APP_DIR/web_ui"
cp -R "$SCRIPT_DIR/assets" "$APP_DIR/assets"

cat > "$BIN_DIR/cdid-freecam" <<'EXEC'
#!/usr/bin/env bash
cd "$HOME/.local/share/cdid-freecam/app"
if python3 -c "import tkinter" >/dev/null 2>&1 && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
  exec python3 main.py --run-portable "$@"
else
  exec python3 main.py --run-portable --headless "$@"
fi
EXEC
chmod 755 "$BIN_DIR/cdid-freecam"

cat > "$DESKTOP_DIR/cdid-freecam.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=CDID Freecam Studio
Comment=Kontrol kamera Roblox CDID dari browser HP
Exec=$BIN_DIR/cdid-freecam
Terminal=false
Categories=Utility;Game;
DESKTOP

echo "Terpasang di: $APP_DIR"
echo "Jalankan dengan perintah: cdid-freecam"
"""

LINUX_README = """CDID Freecam Studio untuk Linux (x86_64 & ARM64)

Cara menjalankan langsung:
1. Ekstrak arsip: tar -xzf cdid-freecam-linux.tar.gz
2. Jalankan: ./cdid-freecam-linux/start-cdid-freecam.sh

Install ke menu aplikasi:
  bash cdid-freecam-linux/install-linux.sh

Dependensi sistem yang disarankan:
- python3 (dan python3-tk untuk jendela GUI)
- xdotool (X11) atau ydotool (Wayland) untuk kontrol kamera
- grim atau scrot untuk preview layar & foto
- openssl untuk HTTPS gyroscope lokal
- Roblox via Sober (Flatpak) atau Vinegar
"""


def _iter_source_files() -> list[tuple[str, bytes]]:
    import importlib.util

    protect_script = ROOT_DIR / "scripts" / "protect-freecam.py"
    spec = importlib.util.spec_from_file_location("protect_freecam", protect_script)
    if spec is None or spec.loader is None:
        raise RuntimeError("Tidak dapat memuat scripts/protect-freecam.py")
    protect_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(protect_mod)
    staged_dir = protect_mod.build_protected_staging()

    items: list[tuple[str, bytes]] = []
    main_py = staged_dir / "main.py"
    items.append(("main.py", main_py.read_bytes().replace(b"\r\n", b"\n")))

    for sub in ("freecam_receiver", "web_ui", "assets"):
        folder = staged_dir / sub
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*")):
            if not path.is_file():
                continue
            if "__pycache__" in path.parts or path.suffix == ".pyc":
                continue
            rel = path.relative_to(staged_dir).as_posix()
            raw = path.read_bytes()
            if path.suffix in (".py", ".js", ".css", ".html", ".svg", ".txt", ".sh", ".command"):
                raw = raw.replace(b"\r\n", b"\n")
            items.append((rel, raw))
    return items


def _to_lf(text: str) -> bytes:
    return text.replace("\r\n", "\n").encode("utf-8")


def _zip_add(zf: zipfile.ZipFile, arcname: str, data: bytes, executable: bool = False) -> None:
    info = zipfile.ZipInfo(arcname)
    info.date_time = (2026, 12, 30, 0, 0, 0)
    mode = 0o100755 if executable else 0o100644
    info.external_attr = mode << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    zf.writestr(info, data)


def _tar_add(tf: tarfile.TarFile, arcname: str, data: bytes, executable: bool = False) -> None:
    info = tarfile.TarInfo(name=arcname)
    info.size = len(data)
    info.mode = 0o755 if executable else 0o644
    info.mtime = 1798588800
    tf.addfile(info, io.BytesIO(data))


def build_packages() -> tuple[Path, Path]:
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    sources = _iter_source_files()

    mac_zip = DOWNLOADS_DIR / "cdid-freecam-macos.zip"
    with zipfile.ZipFile(mac_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        _zip_add(zf, f"{MACOS_ROOT}/Start CDID Freecam.command", _to_lf(MACOS_LAUNCHER), executable=True)
        _zip_add(zf, f"{MACOS_ROOT}/install-macos.sh", _to_lf(MACOS_INSTALLER), executable=True)
        _zip_add(zf, f"{MACOS_ROOT}/README-macOS.txt", _to_lf(MACOS_README), executable=False)
        for rel, data in sources:
            _zip_add(zf, f"{MACOS_ROOT}/{rel}", data, executable=False)

    linux_tar = DOWNLOADS_DIR / "cdid-freecam-linux.tar.gz"
    with tarfile.open(linux_tar, "w:gz") as tf:
        _tar_add(tf, f"{LINUX_ROOT}/start-cdid-freecam.sh", _to_lf(LINUX_LAUNCHER), executable=True)
        _tar_add(tf, f"{LINUX_ROOT}/install-linux.sh", _to_lf(LINUX_INSTALLER), executable=True)
        _tar_add(tf, f"{LINUX_ROOT}/README-Linux.txt", _to_lf(LINUX_README), executable=False)
        for rel, data in sources:
            _tar_add(tf, f"{LINUX_ROOT}/{rel}", data, executable=False)

    return mac_zip, linux_tar


def main() -> None:
    mac_zip, linux_tar = build_packages()
    print(f"[ok] {mac_zip.name} ({mac_zip.stat().st_size} bytes)")
    print(f"[ok] {linux_tar.name} ({linux_tar.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
