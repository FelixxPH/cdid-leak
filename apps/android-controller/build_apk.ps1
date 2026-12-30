param(
    [ValidateSet("debug", "release")]
    [string]$Variant = "release"
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Resolve-Path (Join-Path $ScriptDir "..\..")
$DownloadsDir = Join-Path $RepoRoot "downloads"
$ToolsDir = Join-Path $env:LOCALAPPDATA "CDIDBuildTools"

function Find-JavaHome {
    $candidates = @(
        $env:JAVA_HOME,
        (Join-Path $ToolsDir "jdk-17"),
        "C:\Program Files\Android\Android Studio\jbr",
        "C:\Program Files\Eclipse Adoptium\jdk-17",
        "C:\Program Files\Java\jdk-17"
    )
    if (Test-Path $ToolsDir) {
        $candidates += (Get-ChildItem $ToolsDir -Directory -Filter "jdk-17*" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName)
    }
    if (Test-Path "C:\Program Files\Eclipse Adoptium") {
        $candidates += (Get-ChildItem "C:\Program Files\Eclipse Adoptium" -Directory -Filter "jdk-17*" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName)
    }
    foreach ($c in $candidates) {
        if ($c -and (Test-Path (Join-Path $c "bin\java.exe"))) {
            return $c
        }
    }
    return $null
}

function Find-AndroidHome {
    $candidates = @(
        $env:ANDROID_HOME,
        $env:ANDROID_SDK_ROOT,
        (Join-Path $env:LOCALAPPDATA "Android\Sdk"),
        "C:\Android\Sdk"
    )
    foreach ($c in $candidates) {
        if ($c -and (Test-Path (Join-Path $c "platforms"))) {
            return $c
        }
    }
    return $null
}

function Find-GradleCmd {
    $wrapper = Join-Path $ScriptDir "gradlew.bat"
    if (Test-Path $wrapper) { return $wrapper }
    $onPath = Get-Command gradle -ErrorAction SilentlyContinue
    if ($onPath) { return $onPath.Source }
    $portable = Join-Path $ToolsDir "gradle-8.9\bin\gradle.bat"
    if (Test-Path $portable) { return $portable }
    return $null
}

$JavaHome = Find-JavaHome
if (-not $JavaHome) {
    throw "JDK 17 tidak ditemukan. Pasang JDK 17 atau letakkan di $ToolsDir\jdk-17."
}
$env:JAVA_HOME = $JavaHome
$env:Path = "$(Join-Path $JavaHome 'bin');$env:Path"

$AndroidHome = Find-AndroidHome
if (-not $AndroidHome) {
    throw "Android SDK tidak ditemukan. Pasang Android SDK di $env:LOCALAPPDATA\Android\Sdk."
}
$env:ANDROID_HOME = $AndroidHome
$env:ANDROID_SDK_ROOT = $AndroidHome

$GradleCmd = Find-GradleCmd
if (-not $GradleCmd) {
    throw "Gradle tidak ditemukan. Letakkan Gradle 8.9 di $ToolsDir\gradle-8.9."
}

$EscapedSdk = $AndroidHome -replace "\\", "\\\\"
Set-Content -Path (Join-Path $ScriptDir "local.properties") -Value "sdk.dir=$EscapedSdk" -Encoding ASCII

$KeystoreDir = Join-Path $env:LOCALAPPDATA "CDIDFreecam"
$KeystorePath = Join-Path $KeystoreDir "lixlabs-release.keystore"
$KeyAlias = "lixlabs-freecam"
$KeyPass = "cdidfreecam-local"

if ($Variant -eq "release" -and -not (Test-Path $KeystorePath)) {
    New-Item -ItemType Directory -Force -Path $KeystoreDir | Out-Null
    & (Join-Path $JavaHome "bin\keytool.exe") -genkeypair -v `
        -keystore $KeystorePath `
        -alias $KeyAlias `
        -keyalg RSA -keysize 2048 -validity 10000 `
        -storepass $KeyPass -keypass $KeyPass `
        -dname "CN=LixLabs, OU=CDID Freecam, O=LixLabs, L=Jakarta, C=ID"
    if ($LASTEXITCODE -ne 0) {
        throw "Gagal membuat keystore rilis lokal."
    }
}

Push-Location $ScriptDir
try {
    $gradleArgs = @("--no-daemon")
    if ($Variant -eq "release") {
        $gradleArgs += @(
            "assembleRelease",
            "-PCDID_KEYSTORE_PATH=$KeystorePath",
            "-PCDID_KEYSTORE_PASS=$KeyPass",
            "-PCDID_KEY_ALIAS=$KeyAlias",
            "-PCDID_KEY_PASS=$KeyPass"
        )
        & $GradleCmd @gradleArgs
        if ($LASTEXITCODE -ne 0) { throw "Gradle assembleRelease gagal." }
        $ApkCandidates = @(
            (Join-Path $ScriptDir "app\build\outputs\apk\release\app-release.apk"),
            (Join-Path $ScriptDir "app\build\outputs\apk\release\app-release-unsigned.apk")
        )
    } else {
        $gradleArgs += "assembleDebug"
        & $GradleCmd @gradleArgs
        if ($LASTEXITCODE -ne 0) { throw "Gradle assembleDebug gagal." }
        $ApkCandidates = @(
            (Join-Path $ScriptDir "app\build\outputs\apk\debug\app-debug.apk")
        )
    }

    $BuiltApk = $ApkCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $BuiltApk) {
        throw "Build selesai tetapi file APK tidak ditemukan."
    }

    New-Item -ItemType Directory -Force -Path $DownloadsDir | Out-Null
    Copy-Item -Force $BuiltApk (Join-Path $DownloadsDir "cdid-freecam-android.apk")
    node (Join-Path $RepoRoot "scripts\stage-freecam-downloads.mjs")
    if ($LASTEXITCODE -ne 0) { throw "Gagal memperbarui downloads/release.json." }
    Write-Host "[ok] cdid-freecam-android.apk siap di downloads/cdid-freecam-android.apk"
} finally {
    Pop-Location
}
