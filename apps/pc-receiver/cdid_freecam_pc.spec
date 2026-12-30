# -*- mode: python ; coding: utf-8 -*-

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=[],
    datas=[
        ("assets/cdid_freecam.ico", "assets"),
        ("assets/logo_studio.png", "assets"),
        ("assets/logo_installer.png", "assets"),
        ("web_ui", "web_ui"),
    ],
    hiddenimports=[
        "cryptography.hazmat.bindings._rust",
        "cryptography.hazmat.primitives.asymmetric.ec",
        "cryptography.x509",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["unittest", "pydoc", "doctest", "xmlrpc", "test", "PIL", "Pillow", "numpy"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="cdid-freecam-setup",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    target_arch=None,
    version="version_info.txt",
    manifest="app.manifest",
    icon="assets/cdid_freecam.ico",
)
