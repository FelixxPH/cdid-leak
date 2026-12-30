$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Resolve-Path (Join-Path $ScriptDir "..\..")
$DownloadsDir = Join-Path $RepoRoot "downloads"

function Get-LixLabsCert {
    $CertSubject = "CN=LixLabs, O=LixLabs, C=ID"
    $Cert = Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert -ErrorAction SilentlyContinue |
        Where-Object { $_.Subject -eq $CertSubject -and $_.NotAfter -gt (Get-Date) } |
        Select-Object -First 1
    if (-not $Cert) {
        $Cert = New-SelfSignedCertificate `
            -Type CodeSigningCert `
            -Subject $CertSubject `
            -FriendlyName "LixLabs Code Signing" `
            -CertStoreLocation "Cert:\CurrentUser\My" `
            -HashAlgorithm SHA256 `
            -NotAfter (Get-Date).AddYears(5)
    }
    return $Cert
}

function Sign-Binary([string]$Path) {
    try {
        $Cert = Get-LixLabsCert
        $Sig = Set-AuthenticodeSignature -FilePath $Path -Certificate $Cert -HashAlgorithm SHA256
        Write-Host "[sign] $(Split-Path -Leaf $Path): Status=$($Sig.Status) Signer=$($Cert.Subject)"
    } catch {
        Write-Warning "[sign] Tidak dapat menandatangani $Path secara lokal: $_"
    }
}

function Find-ISCC {
    $cmd = Get-Command iscc -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
        "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        "C:\Program Files\Inno Setup 6\ISCC.exe"
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { return $c }
    }
    return $null
}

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
    Sign-Binary $BuiltExe

    $ISCC = Find-ISCC
    if (-not $ISCC) {
        throw "Inno Setup 6 (ISCC.exe) tidak ditemukan. Pasang dengan: winget install JRSoftware.InnoSetup --scope user"
    }
    & $ISCC (Join-Path $ScriptDir "installer.iss")
    if ($LASTEXITCODE -ne 0) {
        throw "Kompilasi Inno Setup installer gagal."
    }

    $SetupExe = Join-Path $ScriptDir "dist\cdid-freecam-setup.exe"
    if (-not (Test-Path $SetupExe)) {
        throw "Installer $SetupExe tidak ditemukan."
    }
    Sign-Binary $SetupExe

    New-Item -ItemType Directory -Force -Path $DownloadsDir | Out-Null
    Copy-Item -Force $SetupExe (Join-Path $DownloadsDir "cdid-freecam-setup.exe")
    Remove-Item -Force (Join-Path $DownloadsDir "cdid-freecam-pc.exe") -ErrorAction SilentlyContinue
    node (Join-Path $RepoRoot "scripts\stage-freecam-downloads.mjs")
    if ($LASTEXITCODE -ne 0) { throw "Gagal memperbarui downloads/release.json." }
    Write-Host "[ok] cdid-freecam-setup.exe siap di downloads/cdid-freecam-setup.exe"
} finally {
    Pop-Location
}
