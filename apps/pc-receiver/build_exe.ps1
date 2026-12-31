param(
    [switch]$SkipUnix,
    [ValidateSet("auto", "nuitka", "pyinstaller")]
    [string]$Backend = "auto",
    [ValidateSet("auto", "msvc", "clang", "mingw64")]
    [string]$Compiler = "auto"
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Resolve-Path (Join-Path $ScriptDir "..\..")
$DownloadsDir = Join-Path $RepoRoot "downloads"

function Get-LixLabsCert {
    $CertSubject = "CN=LixLabs, O=LixLabs, C=ID"
    $Cert = Get-ChildItem Cert:\CurrentUser\My -ErrorAction SilentlyContinue |
        Where-Object {
            $_.Subject -eq $CertSubject -and
            $_.NotAfter -gt (Get-Date) -and
            $_.HasPrivateKey -and
            ($_.EnhancedKeyUsageList | Where-Object { $_.ObjectId -eq "1.3.6.1.5.5.7.3.3" })
        } |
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

function Get-NuitkaCompilerFlag([string]$Pref) {
    if ($Pref -eq "msvc") { return "--msvc=latest" }
    if ($Pref -eq "clang") { return "--clang" }
    if ($Pref -eq "mingw64") { return "--mingw64" }

    $VsWhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
    if (Test-Path $VsWhere) {
        $VsPath = & $VsWhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
        if ($VsPath) { return "--msvc=latest" }
    }
    if ((Get-Command clang.exe -ErrorAction SilentlyContinue) -or (Test-Path "C:\Program Files\LLVM\bin\clang.exe")) {
        return "--clang"
    }
    return "--mingw64"
}

function Ensure-NuitkaDeps {
    $hasNuitka = $false
    try {
        python -m nuitka --version | Out-Null
        if ($LASTEXITCODE -eq 0) { $hasNuitka = $true }
    } catch {}
    $hasZstd = $false
    try {
        python -c "import zstandard" | Out-Null
        if ($LASTEXITCODE -eq 0) { $hasZstd = $true }
    } catch {}
    if (-not $hasNuitka -or -not $hasZstd) {
        Write-Host "[deps] Installing build dependencies (nuitka, zstandard, pyinstaller)..."
        python -m pip install -r requirements-build.txt
        if ($LASTEXITCODE -ne 0) {
            throw "Gagal memasang dependensi build dari requirements-build.txt."
        }
    }
}

function Ensure-PyInstallerDeps {
    $hasPi = $false
    try {
        python -m PyInstaller --version | Out-Null
        if ($LASTEXITCODE -eq 0) { $hasPi = $true }
    } catch {}
    if (-not $hasPi) {
        Write-Host "[deps] Installing PyInstaller..."
        python -m pip install -r requirements-build.txt
        if ($LASTEXITCODE -ne 0) {
            throw "Gagal memasang PyInstaller."
        }
    }
}

function Invoke-PyInstallerBuild {
    Ensure-PyInstallerDeps
    Write-Host "[pyinstaller] Building protected bundle..."
    python -m PyInstaller --clean --noconfirm cdid_freecam_pc.spec
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller build gagal."
    }
}

Push-Location $ScriptDir
try {
    python (Join-Path $RepoRoot "scripts\protect-freecam.py")
    if ($LASTEXITCODE -ne 0) {
        throw "Gagal membuat protected staging bundle."
    }

    New-Item -ItemType Directory -Force -Path (Join-Path $ScriptDir "dist") | Out-Null
    $BuiltOk = $false

    if ($Backend -in @("auto", "nuitka")) {
        $NuitkaFailed = $false
        try {
            Ensure-NuitkaDeps
            $CompilerFlag = Get-NuitkaCompilerFlag $Compiler
            Write-Host "[nuitka] Compiling native C binary ($CompilerFlag)..."
            python -m nuitka `
                --onefile `
                --windows-console-mode=disable `
                --enable-plugin=tk-inter `
                --include-package=freecam_receiver `
                --include-data-dir=".protected_build/web_ui=web_ui" `
                --include-data-dir=".protected_build/assets=assets" `
                --windows-icon-from-ico="assets/cdid_freecam.ico" `
                --company-name="LixLabs" `
                --product-name="CDID Freecam Studio" `
                --file-version="3.0.4.0" `
                --product-version="3.0.4.0" `
                --file-description="CDID Freecam Studio" `
                --output-dir="dist" `
                --output-filename="cdid-freecam-setup.exe" `
                --remove-output `
                --assume-yes-for-downloads `
                $CompilerFlag `
                main.py
            if ($LASTEXITCODE -ne 0) {
                throw "Nuitka exit code $LASTEXITCODE"
            }
            $BuiltOk = $true
        } catch {
            $NuitkaFailed = $true
            if ($Backend -eq "nuitka") {
                throw "Nuitka build gagal: $_"
            }
            Write-Warning "[nuitka] Build gagal ($_). Fallback ke PyInstaller..."
        }
    }

    if (-not $BuiltOk) {
        Invoke-PyInstallerBuild
    }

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

    if (-not $SkipUnix) {
        Write-Host "[unix] Packaging macOS (.zip) and Linux (.tar.gz)..."
        python (Join-Path $RepoRoot "scripts\package-unix-freecam.py")
        if ($LASTEXITCODE -ne 0) {
            throw "Gagal memaketkan bundle macOS/Linux."
        }
        Write-Host "[manifest] Updating downloads/release.json..."
        node (Join-Path $RepoRoot "scripts\stage-freecam-downloads.mjs") --version 3.0.4
        if ($LASTEXITCODE -ne 0) {
            throw "Gagal memperbarui downloads/release.json."
        }
    }
} finally {
    Pop-Location
}
