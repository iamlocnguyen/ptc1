<#
.SYNOPSIS
    Tu dong dong bo lai cac duong dan tuyet doi ben trong evn\ va mobile\ khi doi vi tri thu muc du an (REQ-139).

.DESCRIPTION
    Khi nguoi dung copy thu muc du an (kem evn\) sang duong dan khac voi may goc (vi du C:\ptc1 thay vi D:\projects\ptc1),
    mot so tep cau hinh chua duong dan cung (pyvenv.cfg, ptc1_lite.ini, mobile\android\local.properties, evn\.ready)
    se bi lech. Script nay kiem tra va cap nhat lai chung ve $ProjectRoot / $EvnRoot hien tai bang UTF-8 khong BOM.
    An toan khi chay lap (idempotent) va tu bo qua neu thu muc evn\ chua ton tai.

.PARAMETER ProjectRoot
    Duong dan goc cua du an PTC1. Mac dinh tu suy ra tu vi tri script (scripts\env\..\..).

.PARAMETER EvnRoot
    Duong dan thu muc evn\. Mac dinh la <ProjectRoot>\evn.

.PARAMETER DryRun
    Chi in ra cac file se duoc cap nhat, khong ghi xuong dia.
#>
param(
    [string]$ProjectRoot = "",
    [string]$EvnRoot = "",
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if ($PSBoundParameters.ContainsKey("ProjectRoot") -and [string]::IsNullOrWhiteSpace($ProjectRoot)) {
    throw "[RELOCATE] Tham so -ProjectRoot khong duoc rong."
}
if ($PSBoundParameters.ContainsKey("EvnRoot") -and [string]::IsNullOrWhiteSpace($EvnRoot)) {
    throw "[RELOCATE] Tham so -EvnRoot khong duoc rong."
}

if (-not $ProjectRoot) {
    $ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
} else {
    if (-not (Test-Path $ProjectRoot)) {
        throw "[RELOCATE] Khong tim thay thu muc ProjectRoot: $ProjectRoot"
    }
    $ProjectRoot = (Resolve-Path $ProjectRoot).Path
}

if (-not $EvnRoot) {
    $EvnRoot = Join-Path $ProjectRoot "evn"
} else {
    $EvnRoot = [System.IO.Path]::GetFullPath($EvnRoot)
}

if ($ProjectRoot -match "\s") {
    throw "[RELOCATE] Duong dan du an khong duoc chua dau cach: $ProjectRoot"
}
if ($EvnRoot -match "\s") {
    throw "[RELOCATE] Duong dan evn\ khong duoc chua dau cach: $EvnRoot"
}

function Write-Utf8NoBom {
    <#
    .SYNOPSIS
        Ghi noi dung chuoi ra tep theo chuan UTF-8 khong BOM.
    .DESCRIPTION
        PowerShell 5.1 Set-Content -Encoding UTF8 luon chen 3 byte BOM lam hong file .ini/.properties/.cfg.
    #>
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Content
    )
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($Path, $Content, $utf8NoBom)
}

function Format-PropertiesPath {
    <#
    .SYNOPSIS
        Escape dau gach cheo nguoc cho file Java .properties (local.properties).
    #>
    param([Parameter(Mandatory = $true)][string]$RawPath)
    return ($RawPath -replace "\\", "\\")
}

# Neu evn\ chua ton tai thi thoat an toan khong tao file rac (S6)
if (-not (Test-Path $EvnRoot)) {
    exit 0
}

$updatedCount = 0

# 1. Cap nhat evn\venv\pyvenv.cfg -> home = <EvnRoot>\python
$pyvenvCfg = Join-Path $EvnRoot "venv\pyvenv.cfg"
if (Test-Path $pyvenvCfg) {
    $expectedHome = Join-Path $EvnRoot "python"
    $raw = [System.IO.File]::ReadAllText($pyvenvCfg)
    if ($raw -match "(?m)^home\s*=\s*(.+?)\s*$") {
        $currentHome = $matches[1].Trim()
        if ($currentHome -ne $expectedHome) {
            $newRaw = [regex]::Replace($raw, "(?m)^home\s*=.*$", "home = $expectedHome")
            if ($DryRun) {
                Write-Host "[RELOCATE][DRY-RUN] Se cap nhat $pyvenvCfg : home = $expectedHome"
            } else {
                Write-Utf8NoBom -Path $pyvenvCfg -Content $newRaw
                Write-Host "[RELOCATE] Da cap nhat pyvenv.cfg -> $expectedHome"
            }
            $updatedCount++
        }
    }
}

# 2. Cap nhat tat ca *.ini trong evn\avd\ (mac dinh ptc1_lite.ini) -> path=<EvnRoot>\avd\<name>.avd
$avdDir = Join-Path $EvnRoot "avd"
if (Test-Path $avdDir) {
    $iniFiles = Get-ChildItem -Path $avdDir -Filter "*.ini" -File -ErrorAction SilentlyContinue
    foreach ($iniFile in $iniFiles) {
        $avdName = [System.IO.Path]::GetFileNameWithoutExtension($iniFile.Name)
        $expectedAvdPath = Join-Path $avdDir "$avdName.avd"
        $raw = [System.IO.File]::ReadAllText($iniFile.FullName)
        if ($raw -match "(?m)^path\s*=\s*(.+?)\s*$") {
            $currentAvdPath = $matches[1].Trim()
            if ($currentAvdPath -ne $expectedAvdPath) {
                $newRaw = [regex]::Replace($raw, "(?m)^path\s*=.*$", "path=$expectedAvdPath")
                if ($DryRun) {
                    Write-Host "[RELOCATE][DRY-RUN] Se cap nhat $($iniFile.FullName) : path=$expectedAvdPath"
                } else {
                    Write-Utf8NoBom -Path $iniFile.FullName -Content $newRaw
                    Write-Host "[RELOCATE] Da cap nhat $($iniFile.Name) -> $expectedAvdPath"
                }
                $updatedCount++
            }
        }
    }
}

# 3. Cap nhat mobile\android\local.properties -> sdk.dir & flutter.sdk
$localProps = Join-Path $ProjectRoot "mobile\android\local.properties"
if (Test-Path $localProps) {
    $expectedSdk = Format-PropertiesPath (Join-Path $EvnRoot "android-sdk")
    $expectedFlutter = Format-PropertiesPath (Join-Path $EvnRoot "flutter")
    $raw = [System.IO.File]::ReadAllText($localProps)
    $newRaw = $raw
    if ($newRaw -match "(?m)^sdk\.dir\s*=") {
        $newRaw = [regex]::Replace($newRaw, "(?m)^sdk\.dir\s*=.*$", "sdk.dir=$expectedSdk")
    }
    if ($newRaw -match "(?m)^flutter\.sdk\s*=") {
        $newRaw = [regex]::Replace($newRaw, "(?m)^flutter\.sdk\s*=.*$", "flutter.sdk=$expectedFlutter")
    }
    if ($newRaw -ne $raw) {
        if ($DryRun) {
            Write-Host "[RELOCATE][DRY-RUN] Se cap nhat $localProps"
        } else {
            Write-Utf8NoBom -Path $localProps -Content $newRaw
            Write-Host "[RELOCATE] Da cap nhat mobile\android\local.properties"
        }
        $updatedCount++
    }
}

# 4. Cap nhat evn\.ready -> evn_root
$readyPath = Join-Path $EvnRoot ".ready"
if (Test-Path $readyPath) {
    try {
        $readyObj = Get-Content -Path $readyPath -Raw -Encoding UTF8 | ConvertFrom-Json
        $currentRoot = if ($readyObj.PSObject.Properties["evn_root"]) { [string]$readyObj.evn_root } else { "" }
        if ($currentRoot.ToLowerInvariant() -ne $EvnRoot.ToLowerInvariant()) {
            $readyObj.evn_root = $EvnRoot.ToLowerInvariant()
            $jsonOut = $readyObj | ConvertTo-Json -Depth 5
            if ($DryRun) {
                Write-Host "[RELOCATE][DRY-RUN] Se cap nhat evn_root trong $readyPath"
            } else {
                Write-Utf8NoBom -Path $readyPath -Content $jsonOut
                Write-Host "[RELOCATE] Da cap nhat evn_root trong evn\.ready"
            }
            $updatedCount++
        }
    } catch {
        Write-Warning "[RELOCATE] Khong the doc JSON tu $readyPath : $($_.Exception.Message)"
    }
}

# 5. Xoa mobile\.dart_tool\package_config.json neu dang tro sang duong dan pub cache cu
$pkgCfgPath = Join-Path $ProjectRoot "mobile\.dart_tool\package_config.json"
if (Test-Path $pkgCfgPath) {
    $expectedPubUri = ("file:///" + ((Join-Path $EvnRoot "cache\pub") -replace "\\", "/")).ToLowerInvariant()
    $pkgRaw = [System.IO.File]::ReadAllText($pkgCfgPath).ToLowerInvariant()
    if (($pkgRaw -match "evn/cache/pub") -and ($pkgRaw -notmatch [regex]::Escape($expectedPubUri))) {
        if ($DryRun) {
            Write-Host "[RELOCATE][DRY-RUN] Se xoa package_config.json cu de flutter pub get tao lai: $pkgCfgPath"
        } else {
            Remove-Item -Path $pkgCfgPath -Force
            Write-Host "[RELOCATE] Da xoa package_config.json cu (flutter se tu tao lai khi chay)."
        }
        $updatedCount++
    }
}

if ($updatedCount -gt 0 -and (-not $DryRun)) {
    Write-Host "[RELOCATE] Hoan tat dong bo $updatedCount tep cau hinh ve $ProjectRoot."
}
exit 0
