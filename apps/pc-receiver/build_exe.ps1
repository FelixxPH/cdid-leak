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

Push-Location $ScriptDir
try {
    python -m PyInstaller --version | Out-Null
} catch {
    Write-Host "Installing build dependency (pyinstaller)..."
    python -m pip install -r requirements-build.txt
}

try {
    python (Join-Path $RepoRoot "scripts\protect-freecam.py")
    if ($LASTEXITCODE -ne 0) {
        throw "Gagal membuat protected staging bundle."
    }
    python -m PyInstaller --clean --noconfirm cdid_freecam_pc.spec
    $SetupExe = Join-Path $ScriptDir "dist\cdid-freecam-setup.exe"
    if (-not (Test-Path $SetupExe)) {
        throw "Build selesai tetapi $SetupExe tidak ditemukan."
    }
    Sign-Binary $SetupExe

    New-Item -ItemType Directory -Force -Path $DownloadsDir | Out-Null
    Copy-Item -Force $SetupExe (Join-Path $DownloadsDir "cdid-freecam-setup.exe")
    Remove-Item -Force (Join-Path $DownloadsDir "cdid-freecam-pc.exe") -ErrorAction SilentlyContinue
    Remove-Item -Force (Join-Path $DownloadsDir "cdid-freecam-android.apk") -ErrorAction SilentlyContinue

    $SizeBytes = (Get-Item $SetupExe).Length
    $SizeMb = [Math]::Round($SizeBytes / 1MB, 2)
    Write-Host "[ok] cdid-freecam-setup.exe siap ($SizeMb MiB)"
    if ($SizeBytes -gt 25MB) {
        Write-Warning "[warn] Ukuran $SizeMb MiB melebihi batas 25 MiB Cloudflare Pages."
    }
} finally {
    Pop-Location
}
