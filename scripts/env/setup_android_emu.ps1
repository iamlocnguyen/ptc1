<#
.SYNOPSIS
    Cai dat portable OpenJDK 17, Android Command-Line Tools, SDK toi gian va AVD sieu nhe trong evn\ (REQ-138).

.DESCRIPTION
    Script tai va giai nen 100% moi truong chay Android Emulator vao thu muc evn\ cua du an PTC1
    (khong cai phan mem ra Windows). Ho tro chay lap (idempotent): bo qua cac thanh phan da ton tai.

.PARAMETER AvdName
    Ten AVD se tao trong evn\avd (mac dinh: ptc1_lite).

.PARAMETER RamMb
    Dung luong RAM cua AVD tinh bang MB (mac dinh: 640 cho Android 11 + app-profile.apk - REQ-138/140).

.PARAMETER CompileApi
    Phien ban Android compileSdk can cai theo Flutter SDK (mac dinh: 36).

.PARAMETER BuildToolsVersion
    Phien ban Android build-tools tuong ung (mac dinh: 36.0.0).

.PARAMETER SystemImagePackage
    Goi system-image cho AVD (mac dinh: system-images;android-30;default;x86_64 - Android 11 on dinh tren Emulator 37 + WHPX).

.PARAMETER RecreateAvd
    Bat buoc xoa va tao lai AVD sach (tu dong bat khi phat hien AVD cu dang dung system-image khac).
#>
param(
    [string]$AvdName = "ptc1_lite",
    [int]$RamMb = 640,
    [int]$CompileApi = 36,
    [string]$BuildToolsVersion = "36.0.0",
    [string]$SystemImagePackage = "system-images;android-30;default;x86_64",
    [switch]$RecreateAvd
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# Validate dau vao truoc khi thao tac (S1/S2/S3)
if ([string]::IsNullOrWhiteSpace($AvdName) -or ($AvdName -notmatch "^[a-zA-Z0-9._-]+$")) {
    throw "[SETUP] Ten AVD khong hop le: '$AvdName' (chi chap nhan chu, so, '.', '_', '-')."
}
if ($RamMb -lt 512 -or $RamMb -gt 8192) {
    throw "[SETUP] RamMb=$RamMb ngoai khoang cho phep [512..8192]."
}
if ($SystemImagePackage -notmatch "^system-images;android-\d+;[a-z0-9_-]+;(x86_64|x86|arm64-v8a|armeabi-v7a)$") {
    throw "[SETUP] SystemImagePackage khong hop le: '$SystemImagePackage'."
}

. (Join-Path $PSScriptRoot "env.ps1")

$EvnRoot = $env:PTC1_EVN
$JavaDir = Join-Path $EvnRoot "java"
$SdkDir = Join-Path $EvnRoot "android-sdk"
$CmdlineLatest = Join-Path $SdkDir "cmdline-tools\latest"
$AvdDir = Join-Path $EvnRoot "avd"
$DownloadsDir = Join-Path $EvnRoot "cache\downloads"

foreach ($dir in @($SdkDir, $AvdDir, $DownloadsDir, $env:ANDROID_USER_HOME, $env:GRADLE_USER_HOME)) {
    if (-not (Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
}

# Bat TLS 1.2 cho PowerShell 5.1 khi tai tu Adoptium/Google
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

function Invoke-SafeDownload {
    <#
    .SYNOPSIS
        Tai tep qua HTTPS bang curl.exe (hoac Invoke-WebRequest fallback) voi xac minh kich thuoc > 0.
    #>
    param(
        [Parameter(Mandatory = $true)][string]$Url,
        [Parameter(Mandatory = $true)][string]$OutFile
    )
    if ((Test-Path $OutFile) -and ((Get-Item $OutFile).Length -gt 1024)) {
        Write-Host "[*] Da co san file tai: $OutFile"
        return
    }
    $tmpFile = "$OutFile.part"
    if (Test-Path $tmpFile) { Remove-Item $tmpFile -Force }

    Write-Host "[*] Dang tai $Url ..."
    $curlExe = Get-Command curl.exe -ErrorAction SilentlyContinue
    if ($curlExe) {
        & $curlExe.Source -fL --retry 3 --retry-delay 3 -o $tmpFile $Url
        if ($LASTEXITCODE -ne 0) {
            if (Test-Path $tmpFile) { Remove-Item $tmpFile -Force }
            throw "[SETUP] Tai that bai ($LASTEXITCODE): $Url"
        }
    } else {
        Invoke-WebRequest -Uri $Url -OutFile $tmpFile -UseBasicParsing
    }

    if (-not (Test-Path $tmpFile) -or ((Get-Item $tmpFile).Length -le 1024)) {
        if (Test-Path $tmpFile) { Remove-Item $tmpFile -Force }
        throw "[SETUP] Tep tai ve bi rong hoac hong: $Url"
    }
    Move-Item -Path $tmpFile -Destination $OutFile -Force
}

# 1. Cai portable OpenJDK 17 (Eclipse Temurin) vao evn\java
$JavaExe = Join-Path $JavaDir "bin\java.exe"
if (-not (Test-Path $JavaExe)) {
    $jdkZip = Join-Path $DownloadsDir "temurin-jdk17-win-x64.zip"
    $jdkUrl = "https://api.adoptium.net/v3/binary/latest/17/ga/windows/x64/jdk/hotspot/normal/eclipse"
    Invoke-SafeDownload -Url $jdkUrl -OutFile $jdkZip

    $jdkStage = Join-Path $DownloadsDir "jdk17_extract"
    if (Test-Path $jdkStage) { Remove-Item $jdkStage -Recurse -Force }
    Write-Host "[*] Dang giai nen OpenJDK 17 vao evn\java..."
    Expand-Archive -Path $jdkZip -DestinationPath $jdkStage -Force

    $innerDir = Get-ChildItem -Path $jdkStage -Directory | Select-Object -First 1
    if (-not $innerDir) {
        throw "[SETUP] Cau truc zip OpenJDK 17 khong hop le."
    }
    if (Test-Path $JavaDir) { Remove-Item $JavaDir -Recurse -Force }
    Move-Item -Path $innerDir.FullName -Destination $JavaDir -Force
    Remove-Item $jdkStage -Recurse -Force
    Remove-Item $jdkZip -Force
}
Write-Host "[V] OpenJDK 17 san sang: $JavaExe"

# 2. Cai Android Command-Line Tools vao evn\android-sdk\cmdline-tools\latest
$SdkManagerBat = Join-Path $CmdlineLatest "bin\sdkmanager.bat"
if (-not (Test-Path $SdkManagerBat)) {
    $cmdlineZip = Join-Path $DownloadsDir "commandlinetools-win-latest.zip"
    $cmdlineUrl = "https://dl.google.com/android/repository/commandlinetools-win-11076708_latest.zip"
    Invoke-SafeDownload -Url $cmdlineUrl -OutFile $cmdlineZip

    $cmdlineStage = Join-Path $DownloadsDir "cmdline_extract"
    if (Test-Path $cmdlineStage) { Remove-Item $cmdlineStage -Recurse -Force }
    Write-Host "[*] Dang giai nen Android Command-Line Tools..."
    Expand-Archive -Path $cmdlineZip -DestinationPath $cmdlineStage -Force

    $extractedCmdline = Join-Path $cmdlineStage "cmdline-tools"
    if (-not (Test-Path (Join-Path $extractedCmdline "bin\sdkmanager.bat"))) {
        throw "[SETUP] Khong tim thay bin\sdkmanager.bat sau khi giai nen."
    }
    $cmdlineParent = Join-Path $SdkDir "cmdline-tools"
    if (-not (Test-Path $cmdlineParent)) { New-Item -ItemType Directory -Path $cmdlineParent -Force | Out-Null }
    if (Test-Path $CmdlineLatest) { Remove-Item $CmdlineLatest -Recurse -Force }
    Move-Item -Path $extractedCmdline -Destination $CmdlineLatest -Force
    Remove-Item $cmdlineStage -Recurse -Force
    Remove-Item $cmdlineZip -Force
}
Write-Host "[V] sdkmanager san sang: $SdkManagerBat"

# Nap lai env.ps1 de PATH cap nhat them evn\java\bin & evn\android-sdk\...
. (Join-Path $PSScriptRoot "env.ps1")

# 3. Chap nhan license va cai goi Android SDK toi gian
Write-Host "[*] Dang chap nhan Android SDK licenses..."
$yesInput = ("y`n" * 30)
$yesInput | & $SdkManagerBat --sdk_root="$SdkDir" --licenses | Out-Null

$packages = @(
    "platform-tools",
    "emulator",
    "platforms;android-$CompileApi",
    "build-tools;$BuildToolsVersion",
    $SystemImagePackage
)
Write-Host "[*] Dang cai cac goi Android SDK toi gian: $($packages -join ', ')"
$yesInput | & $SdkManagerBat --sdk_root="$SdkDir" @packages
if ($LASTEXITCODE -ne 0) {
    throw "[SETUP] sdkmanager cai goi that bai (exit $LASTEXITCODE)."
}

# Nap lai PATH de nhan emulator.exe va adb.exe
. (Join-Path $PSScriptRoot "env.ps1")

# 4. Kiem tra tang toc phan cung WHPX
$EmulatorExe = Join-Path $SdkDir "emulator\emulator.exe"
Write-Host "[*] Kiem tra tang toc phan cung (emulator -accel-check)..."
& $EmulatorExe -accel-check

# 5. Tao (hoac tai tao neu lech system-image) AVD sieu nhe trong evn\avd
$AvdManagerBat = Join-Path $CmdlineLatest "bin\avdmanager.bat"
$AvdIni = Join-Path $AvdDir "$AvdName.ini"
$AvdConfigIni = Join-Path $AvdDir "$AvdName.avd\config.ini"
$ExpectedSysDir = ($SystemImagePackage -replace ";", "\") + "\"
$AvdAbi = ($SystemImagePackage -split ";")[-1]

$needCreate = $RecreateAvd -or (-not (Test-Path $AvdIni))
if ((-not $needCreate) -and (Test-Path $AvdConfigIni)) {
    # Tu phat hien AVD cu dang dung system-image khac (vd: android-30 -> android-28) de dung lai sach
    $curConfigText = Get-Content -Path $AvdConfigIni -Raw -Encoding UTF8
    if ($curConfigText -notmatch [regex]::Escape($ExpectedSysDir)) {
        Write-Host "[*] Phat hien AVD '$AvdName' dang dung system-image khac -> tao lai voi $SystemImagePackage..."
        $needCreate = $true
    }
}

if ($needCreate) {
    # Xoa sach ca .ini va .avd cu de avdmanager tao moi 100% (tranh sot userdata/encryptionkey tu API khac)
    $avdContentDir = Join-Path $AvdDir "$AvdName.avd"
    if (Test-Path $AvdIni) { Remove-Item -Path $AvdIni -Force -ErrorAction SilentlyContinue }
    if (Test-Path $avdContentDir) { Remove-Item -Path $avdContentDir -Recurse -Force -ErrorAction SilentlyContinue }
    Write-Host "[*] Dang tao AVD sieu nhe '$AvdName' ($SystemImagePackage, ABI=$AvdAbi)..."
    "no`n" | & $AvdManagerBat create avd --force --name $AvdName --package $SystemImagePackage --abi $AvdAbi
    if ($LASTEXITCODE -ne 0) {
        throw "[SETUP] avdmanager tao AVD '$AvdName' that bai (exit $LASTEXITCODE)."
    }
    # Xoa marker debloat cu de lan boot dau cua AVD moi chay lai buoc tat app he thong thua
    $debloatMarker = Join-Path $AvdDir "$AvdName.avd\.ptc1_debloated"
    if (Test-Path $debloatMarker) { Remove-Item -Path $debloatMarker -Force -ErrorAction SilentlyContinue }
}

# Tinh chinh config.ini cua AVD ve cau hinh sieu nhe (REQ-140: 600MB RAM, 480x854, giu GPS & sdCard, tat cam bien thua)
if (-not (Test-Path $AvdConfigIni)) {
    throw "[SETUP] Khong tim thay file cau hinh AVD: $AvdConfigIni"
}

$apiMatch = [regex]::Match($SystemImagePackage, "android-(\d+)")
$apiNum = if ($apiMatch.Success) { $apiMatch.Groups[1].Value } else { "30" }
$displayLabel = if ($apiNum -eq "30") { "PTC1 Lite Android 11" } else { "PTC1 Lite API $apiNum" }

$desiredProps = [ordered]@{
    "avd.ini.displayname"                 = $displayLabel
    "hw.cpu.ncore"                        = "2"
    "hw.ramSize"                          = "$RamMb"
    "vm.heapSize"                         = "192"
    "hw.lcd.width"                        = "480"
    "hw.lcd.height"                       = "854"
    "hw.lcd.density"                      = "213"
    "hw.gpu.enabled"                      = "yes"
    "hw.gpu.mode"                         = "auto"
    "hw.audioInput"                       = "no"
    "hw.audioOutput"                      = "no"
    "hw.gsmModem"                         = "yes"
    "hw.sdCard"                           = "yes"
    "sdcard.size"                         = "256 MB"
    "hw.gps"                              = "yes"
    "hw.keyboard"                         = "yes"
    "hw.camera.back"                      = "none"
    "hw.camera.front"                     = "none"
    "showDeviceFrame"                     = "no"
    "disk.dataPartition.size"             = "2G"
}

$lines = Get-Content -Path $AvdConfigIni -Encoding UTF8
$map = [ordered]@{}
foreach ($line in $lines) {
    if ($line -match "^\s*([^#=]+?)\s*=\s*(.*)$") {
        $map[$matches[1].Trim()] = $matches[2].Trim()
    }
}
foreach ($k in $desiredProps.Keys) {
    $map[$k] = $desiredProps[$k]
}
$outLines = foreach ($k in $map.Keys) { "$k=$($map[$k])" }
[System.IO.File]::WriteAllLines($AvdConfigIni, $outLines, (New-Object System.Text.UTF8Encoding($false)))

Write-Host "[V] Da tao & toi uu AVD '$AvdName' ($displayLabel, RAM=${RamMb}MB, 480x854, 213dpi) tai $AvdDir"
