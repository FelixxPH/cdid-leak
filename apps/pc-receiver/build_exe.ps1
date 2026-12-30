$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Resolve-Path (Join-Path $ScriptDir "..\..")
$DownloadsDir = Join-Path $RepoRoot "downloads"

Push-Location $ScriptDir
try {
    python -m PyInstaller --version | Out-Null
} catch {
    Write-Host "Installing build dependency (pyinstaller)..."
    python -m pip install -r requirements-build.txt
}

try {
    python -m PyInstaller --clean --noconfirm cdid_freecam_pc.spec
    $BuiltExe = Join-Path $ScriptDir "dist\cdid-freecam-pc.exe"
    if (-not (Test-Path $BuiltExe)) {
        throw "Build selesai tetapi $BuiltExe tidak ditemukan."
    }
    New-Item -ItemType Directory -Force -Path $DownloadsDir | Out-Null
    Copy-Item -Force $BuiltExe (Join-Path $DownloadsDir "cdid-freecam-pc.exe")
    node (Join-Path $RepoRoot "scripts\stage-freecam-downloads.mjs")
    Write-Host "[ok] cdid-freecam-pc.exe siap di downloads/cdid-freecam-pc.exe"
} finally {
    Pop-Location
}
