<#
.SYNOPSIS
    Syncs the Windows host's real geographic location into a running Android Emulator.

.DESCRIPTION
    Resolves coordinates using a priority fallback chain and injects them into the
    Android Emulator via `adb -s <serial> emu geo fix <lon> <lat>`:
      1. Manual override via environment variables `EMU_GPS_LAT` and `EMU_GPS_LON` (both required).
      2. Windows Location Services (`System.Device.Location.GeoCoordinateWatcher`, real Wi-Fi/GPS).
      3. HTTPS IP geolocation (`https://ipwho.is/`, skipped when `EMU_GPS_NO_IP=1`).
      4. Safe last-resort fallback to Gia Lam - Hanoi (`21.006256, 105.932365`) so the emulator
         never stays at Android's default California (Googleplex) coordinates.

    Designed to be non-fatal by default (exits 0 with warnings) so `run_android_emu.cmd`
    never blocks `flutter run`. Pass `-Strict` to exit 1 when GPS injection fails.

.PARAMETER Serial
    ADB device serial of the target emulator (e.g. `emulator-5554`). Auto-detected if omitted.

.PARAMETER AdbExe
    Path to `adb.exe`. Resolved from `ANDROID_HOME` or `<repo>\evn\android-sdk\platform-tools\adb.exe` if omitted.

.PARAMETER TimeoutSec
    Maximum wait time in seconds for Windows Location Services (clamped to 1..30, default 6).

.PARAMETER SkipWindowsLocation
    Skips Windows Location Services (useful for testing fallback behavior).

.PARAMETER DryRun
    Resolves and prints the coordinate without calling `adb`.

.PARAMETER Strict
    Exits with code 1 if `adb.exe` is missing, no emulator is attached, or `adb emu geo fix` fails.
#>
[CmdletBinding()]
param(
    [string]$Serial = "",
    [string]$AdbExe = "",
    [int]$TimeoutSec = 6,
    [switch]$SkipWindowsLocation,
    [switch]$DryRun,
    [switch]$Strict
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# Reference fallback matching mobile/lib/utils/location_guard.dart (VNUA / Gia Lam - Hanoi)
$script:DefaultGiaLamLat = 21.006256
$script:DefaultGiaLamLon = 105.932365
$script:InvariantCulture = [System.Globalization.CultureInfo]::InvariantCulture

# Clamp timeout to a safe range so malformed values cannot hang or underflow
if ($TimeoutSec -lt 1) { $TimeoutSec = 1 }
if ($TimeoutSec -gt 30) { $TimeoutSec = 30 }

<#
.SYNOPSIS
    Validates that a latitude/longitude pair is finite, in geographic bounds, and not Null Island (0, 0).
.PARAMETER Lat
    Latitude in decimal degrees, expected within [-90, 90].
.PARAMETER Lon
    Longitude in decimal degrees, expected within [-180, 180].
.OUTPUTS
    [bool] True when valid; otherwise False.
#>
function Test-ValidCoordinate {
    param(
        [double]$Lat,
        [double]$Lon
    )
    if ([double]::IsNaN($Lat) -or [double]::IsInfinity($Lat)) { return $false }
    if ([double]::IsNaN($Lon) -or [double]::IsInfinity($Lon)) { return $false }
    if ($Lat -lt -90.0 -or $Lat -gt 90.0) { return $false }
    if ($Lon -lt -180.0 -or $Lon -gt 180.0) { return $false }
    if ($Lat -eq 0.0 -and $Lon -eq 0.0) { return $false }
    return $true
}

<#
.SYNOPSIS
    Parses a decimal coordinate string strictly using InvariantCulture (dot decimal only).
.PARAMETER RawValue
    Raw string input (trimmed before parsing).
.PARAMETER ParsedValue
    Output reference receiving the parsed double on success.
.OUTPUTS
    [bool] True when parsed as a valid finite double with dot decimal separator; otherwise False.
#>
function Try-ParseInvariantDouble {
    param(
        [AllowNull()][string]$RawValue,
        [ref]$ParsedValue
    )
    if ([string]::IsNullOrWhiteSpace($RawValue)) { return $false }
    $trimmed = $RawValue.Trim()
    # Reject comma decimals explicitly because NumberStyles.Float with InvariantCulture rejects ','
    # and we never want locale-formatted coordinates silently accepted or misparsed.
    if ($trimmed.Contains(',')) { return $false }

    $tmp = 0.0
    $ok = [double]::TryParse(
        $trimmed,
        [System.Globalization.NumberStyles]::Float,
        $script:InvariantCulture,
        [ref]$tmp
    )
    if (-not $ok -or [double]::IsNaN($tmp) -or [double]::IsInfinity($tmp)) {
        return $false
    }
    $ParsedValue.Value = $tmp
    return $true
}

<#
.SYNOPSIS
    Attempts to resolve manual override coordinates from EMU_GPS_LAT and EMU_GPS_LON.
.DESCRIPTION
    Requires both variables to be set and valid. Partial or malformed values log a warning
    and return $null so the fallback chain can continue cleanly.
.OUTPUTS
    [hashtable] @{ Lat = [double]; Lon = [double]; Source = 'env-override' } or $null.
#>
function Try-GetEnvCoordinate {
    $rawLat = $env:EMU_GPS_LAT
    $rawLon = $env:EMU_GPS_LON
    $hasLat = -not [string]::IsNullOrWhiteSpace($rawLat)
    $hasLon = -not [string]::IsNullOrWhiteSpace($rawLon)

    if (-not $hasLat -and -not $hasLon) {
        return $null
    }
    if (-not ($hasLat -and $hasLon)) {
        Write-Host "[!] [geo] Ignored partial EMU_GPS_LAT/EMU_GPS_LON override (both are required)."
        return $null
    }

    $lat = 0.0
    $lon = 0.0
    $latOk = Try-ParseInvariantDouble -RawValue $rawLat -ParsedValue ([ref]$lat)
    $lonOk = Try-ParseInvariantDouble -RawValue $rawLon -ParsedValue ([ref]$lon)
    if (-not ($latOk -and $lonOk) -or -not (Test-ValidCoordinate -Lat $lat -Lon $lon)) {
        Write-Host "[!] [geo] Ignored invalid EMU_GPS_LAT/EMU_GPS_LON override ('$rawLat', '$rawLon')."
        return $null
    }

    return @{
        Lat    = $lat
        Lon    = $lon
        Source = 'env-override'
    }
}

<#
.SYNOPSIS
    Queries Windows Location Services via .NET GeoCoordinateWatcher for real host coordinates.
.PARAMETER WaitSeconds
    Maximum seconds to wait for a non-unknown fix.
.OUTPUTS
    [hashtable] @{ Lat = [double]; Lon = [double]; Source = 'windows-location' } or $null.
#>
function Try-GetWindowsLocation {
    param([int]$WaitSeconds = 6)

    $watcher = $null
    try {
        Add-Type -AssemblyName System.Device -ErrorAction Stop
        # Default accuracy uses Wi-Fi/network triangulation on laptops without stalling like High accuracy.
        $watcher = New-Object System.Device.Location.GeoCoordinateWatcher(
            [System.Device.Location.GeoPositionAccuracy]::Default
        )
        $null = $watcher.TryStart($false, [TimeSpan]::FromSeconds($WaitSeconds))
        $deadline = (Get-Date).AddSeconds($WaitSeconds)

        # Status=Ready can fire before Position.Location.IsUnknown becomes False; poll until known or timeout.
        while ($watcher.Permission -ne 'Denied' -and $watcher.Position.Location.IsUnknown -and (Get-Date) -lt $deadline) {
            if ($watcher.Status -eq 'Disabled') { break }
            Start-Sleep -Milliseconds 250
        }

        $loc = $watcher.Position.Location
        if (-not $loc.IsUnknown -and (Test-ValidCoordinate -Lat $loc.Latitude -Lon $loc.Longitude)) {
            return @{
                Lat    = [double]$loc.Latitude
                Lon    = [double]$loc.Longitude
                Source = 'windows-location'
            }
        }
        return $null
    } catch {
        Write-Host "[!] [geo] Windows Location Services unavailable: $($_.Exception.Message)"
        return $null
    } finally {
        # Always stop and dispose the native sensor handle so powershell.exe exits cleanly.
        if ($null -ne $watcher) {
            try { $watcher.Stop() } catch {}
            try { $watcher.Dispose() } catch {}
        }
    }
}

<#
.SYNOPSIS
    Queries HTTPS IP geolocation (ipwho.is) as an approximate real-location backup when Windows Location is unavailable.
.PARAMETER WaitSeconds
    HTTP request timeout in seconds (default 4).
.OUTPUTS
    [hashtable] @{ Lat = [double]; Lon = [double]; Source = 'ip-approx' } or $null.
#>
function Try-GetIpLocation {
    param([int]$WaitSeconds = 4)

    if ($env:EMU_GPS_NO_IP -eq '1') {
        return $null
    }

    try {
        # PowerShell 5.1 defaults to legacy TLS; force TLS 1.2 for HTTPS endpoints.
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        $resp = Invoke-RestMethod -Uri 'https://ipwho.is/' -Method Get -TimeoutSec $WaitSeconds -ErrorAction Stop
        if ($null -eq $resp -or $resp.success -ne $true) {
            return $null
        }

        $lat = 0.0
        $lon = 0.0
        $latOk = Try-ParseInvariantDouble -RawValue ([string]$resp.latitude) -ParsedValue ([ref]$lat)
        $lonOk = Try-ParseInvariantDouble -RawValue ([string]$resp.longitude) -ParsedValue ([ref]$lon)
        if ($latOk -and $lonOk -and (Test-ValidCoordinate -Lat $lat -Lon $lon)) {
            return @{
                Lat    = $lat
                Lon    = $lon
                Source = 'ip-approx'
            }
        }
        return $null
    } catch {
        Write-Host "[!] [geo] HTTPS IP location lookup failed: $($_.Exception.Message)"
        return $null
    }
}

<#
.SYNOPSIS
    Resolves the path to adb.exe from parameter, ANDROID_HOME, or portable evn\android-sdk.
.PARAMETER ExplicitPath
    Optional caller-supplied path to adb.exe.
.OUTPUTS
    [string] Resolved path to adb.exe, or $null if not found.
#>
function Resolve-AdbPath {
    param([string]$ExplicitPath)

    if (-not [string]::IsNullOrWhiteSpace($ExplicitPath) -and (Test-Path -LiteralPath $ExplicitPath)) {
        return $ExplicitPath
    }
    if (-not [string]::IsNullOrWhiteSpace($env:ANDROID_HOME)) {
        $fromEnv = Join-Path $env:ANDROID_HOME 'platform-tools\adb.exe'
        if (Test-Path -LiteralPath $fromEnv) { return $fromEnv }
    }
    $repoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
    $fromEvn = Join-Path $repoRoot 'evn\android-sdk\platform-tools\adb.exe'
    if (Test-Path -LiteralPath $fromEvn) { return $fromEvn }
    return $null
}

<#
.SYNOPSIS
    Auto-detects the first attached Android Emulator serial (`emulator-*`) via `adb devices`.
.PARAMETER AdbPath
    Full path to `adb.exe`.
.OUTPUTS
    [string] Emulator serial (e.g. `emulator-5554`) or $null if none attached.
#>
function Resolve-EmulatorSerial {
    param([string]$AdbPath)

    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $lines = & $AdbPath devices 2>$null
        foreach ($line in $lines) {
            if ($line -match '^(emulator-\d+)\s+device\b') {
                return $Matches[1]
            }
        }
        return $null
    } finally {
        $ErrorActionPreference = $prevEap
    }
}

<#
.SYNOPSIS
    Enables Android location services and sends `adb emu geo fix <lon> <lat>` with KO detection and retry.
.DESCRIPTION
    `adb emu` frequently returns exit code 0 even when the emulator console responds with `KO:`.
    This function captures output and explicitly checks for `OK` without `KO:`, retrying once
    after 2 seconds to handle GNSS HAL / LocationManagerService settling right after boot.
.PARAMETER AdbPath
    Full path to `adb.exe`.
.PARAMETER TargetSerial
    Target emulator serial (e.g. `emulator-5554`).
.PARAMETER Lat
    Validated latitude in decimal degrees.
.PARAMETER Lon
    Validated longitude in decimal degrees.
.OUTPUTS
    [bool] True if `adb emu geo fix` confirmed `OK`; otherwise False.
#>
function Invoke-AdbGeoFix {
    param(
        [string]$AdbPath,
        [string]$TargetSerial,
        [double]$Lat,
        [double]$Lon
    )

    # Fixed 6-decimal format in InvariantCulture avoids both locale commas and scientific notation (1E-05).
    $lonStr = $Lon.ToString('F6', $script:InvariantCulture)
    $latStr = $Lat.ToString('F6', $script:InvariantCulture)

    # Temporarily relax ErrorActionPreference so native stderr redirected via 2>&1
    # does not raise a terminating NativeCommandError in Windows PowerShell 5.1.
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        # Ensure Android location toggle is enabled on fresh AOSP boots (non-fatal if unsupported).
        & $AdbPath -s $TargetSerial shell cmd location set-location-enabled true 2>&1 | Out-Null

        # Note: Android emulator console `geo fix` expects <longitude> <latitude> order.
        for ($attempt = 1; $attempt -le 2; $attempt++) {
            $out = (& $AdbPath -s $TargetSerial emu geo fix $lonStr $latStr 2>&1 | Out-String)
            $exitCode = $LASTEXITCODE
            if ($exitCode -eq 0 -and ($out -match '(?m)\bOK\b') -and ($out -notmatch '\bKO:')) {
                return $true
            }
            if ($attempt -lt 2) {
                Start-Sleep -Seconds 2
            }
        }
        return $false
    } finally {
        $ErrorActionPreference = $prevEap
    }
}

# ==============================================================================
# Main Execution Flow
# ==============================================================================
$coord = Try-GetEnvCoordinate
if ($null -eq $coord -and -not $SkipWindowsLocation) {
    $coord = Try-GetWindowsLocation -WaitSeconds $TimeoutSec
}
if ($null -eq $coord) {
    $coord = Try-GetIpLocation -WaitSeconds 4
}
if ($null -eq $coord) {
    $coord = @{
        Lat    = $script:DefaultGiaLamLat
        Lon    = $script:DefaultGiaLamLon
        Source = 'fallback-gialam'
    }
}

$latDisplay = $coord.Lat.ToString('F6', $script:InvariantCulture)
$lonDisplay = $coord.Lon.ToString('F6', $script:InvariantCulture)

if ($DryRun) {
    Write-Host "[V] [geo] DryRun source=$($coord.Source) lat=$latDisplay lon=$lonDisplay"
    exit 0
}

$resolvedAdb = Resolve-AdbPath -ExplicitPath $AdbExe
if ([string]::IsNullOrWhiteSpace($resolvedAdb)) {
    Write-Host "[!] [geo] Khong tim thay adb.exe; bo qua dong bo toa do GPS."
    if ($Strict) { exit 1 }
    exit 0
}

$targetSerial = if ([string]::IsNullOrWhiteSpace($Serial)) {
    Resolve-EmulatorSerial -AdbPath $resolvedAdb
} else {
    $Serial.Trim()
}

if ([string]::IsNullOrWhiteSpace($targetSerial) -or ($targetSerial -notmatch '^emulator-\d+$')) {
    Write-Host "[!] [geo] Khong co may ao emulator-* hop le ('$targetSerial'); bo qua dong bo toa do GPS."
    if ($Strict) { exit 1 }
    exit 0
}

$ok = Invoke-AdbGeoFix -AdbPath $resolvedAdb -TargetSerial $targetSerial -Lat $coord.Lat -Lon $coord.Lon
if ($ok) {
    Write-Host "[V] [geo] Da dong bo toa do GPS ($latDisplay, $lonDisplay) [source=$($coord.Source)] -> $targetSerial (OK)."
    exit 0
}

Write-Host "[!] [geo] Khong the dat toa do GPS ($latDisplay, $lonDisplay) [source=$($coord.Source)] cho $targetSerial (KO)."
if ($Strict) { exit 1 }
exit 0
