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

    # Sign with a reusable local LixLabs SHA-256 code-signing certificate when available.
    try {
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
        $Sig = Set-AuthenticodeSignature -FilePath $BuiltExe -Certificate $Cert -HashAlgorithm SHA256
        Write-Host "[sign] Status=$($Sig.Status) Signer=$($Cert.Subject)"
    } catch {
        Write-Warning "[sign] Tidak dapat menandatangani exe secara lokal: $_"
    }

    New-Item -ItemType Directory -Force -Path $DownloadsDir | Out-Null
    Copy-Item -Force $BuiltExe (Join-Path $DownloadsDir "cdid-freecam-pc.exe")
    node (Join-Path $RepoRoot "scripts\stage-freecam-downloads.mjs")
    if ($LASTEXITCODE -ne 0) { throw "Gagal memperbarui downloads/release.json." }
    Write-Host "[ok] cdid-freecam-pc.exe siap di downloads/cdid-freecam-pc.exe"
} finally {
    Pop-Location
}
