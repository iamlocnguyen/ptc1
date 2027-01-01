<#
.SYNOPSIS
    Tu dong tai va cai dat 100% moi truong portable PTC1 vao thu muc evn\ tren may Windows moi (REQ-139).

.DESCRIPTION
    Script bootstrap idempotent duoc CHAY_TAT_CA.bat tu dong goi khi phat hien may chua co evn\
    (sau khi git clone). Cai dat day du 100% doc lap trong evn\ khong anh huong Windows global:
      1. Python 3.9.25 (Astral python-build-standalone) + evn\venv + server\requirements.txt
      2. Node.js v24.14.0 + npm + web\node_modules
      3. Flutter 3.44.9 (kem Dart 3.12.2) + flutter pub get cho mobile\
      4. PostgreSQL 14.15 + PostGIS 3.6.1 + initdb UTF-8 tieng Viet (cong 54314)
      5. Tao .env (tu .env.example neu thieu), tao ptc1_db & ptc1_test_db, chay init_database() va seed ảnh minh chung
      6. Goi lai scripts\env\setup_android_emu.ps1 (OpenJDK 17 + Android SDK + AVD ptc1_lite)
      7. Ghi tep dau evn\.ready theo dung schema verify_env.ps1

.PARAMETER EvnRoot
    Thu muc evn\ dich. Mac dinh la <ProjectRoot>\evn. Co the truyen thu muc tam khi kiem thu.

.PARAMETER PgPort
    Cong PostgreSQL co lap trong evn\ (mac dinh: 54314, mien hop le: 1024..65535).

.PARAMETER DryRun
    Chi kiem tra tien dieu kien va in ke hoach cac buoc se thuc hien, KHONG tai mang hay ghi dia.

.PARAMETER SkipAndroidEmu
    Bo qua buoc cai dat OpenJDK 17 + Android SDK + AVD ptc1_lite.

.PARAMETER SkipSeedImages
    Bo qua buoc sinh 307 anh minh chung chung chi (seed_license_proof_images.py).

.PARAMETER SkipWebInstall
    Bo qua buoc chay npm ci trong thu muc web\.

.PARAMETER SkipWhpxEnable
    Khong tu dong mo UAC de bat Windows Hypervisor Platform (WHPX) neu may chua bat.
#>
param(
    [string]$EvnRoot = "",
    [int]$PgPort = 54314,
    [switch]$DryRun,
    [switch]$SkipAndroidEmu,
    [switch]$SkipSeedImages,
    [switch]$SkipWebInstall,
    [switch]$SkipWhpxEnable
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# ==============================================================================
# HANG SO PHIEN BAN & URL CHINH THUC (khop evn\.ready va verify_env.ps1)
# ==============================================================================
$PYTHON_VERSION = "3.9.25"
$PYTHON_URL = "https://github.com/astral-sh/python-build-standalone/releases/download/20251031/cpython-3.9.25+20251031-x86_64-pc-windows-msvc-install_only_stripped.tar.gz"
$PYTHON_ARCHIVE = "cpython-3.9.25-win-x64.tar.gz"

$NODE_VERSION = "v24.14.0"
$NODE_URL = "https://nodejs.org/dist/v24.14.0/node-v24.14.0-win-x64.zip"
$NODE_ARCHIVE = "node-v24.14.0-win-x64.zip"

$FLUTTER_VERSION = "3.44.9"
$DART_VERSION = "3.12.2"
$FLUTTER_URL = "https://storage.googleapis.com/flutter_infra_release/releases/stable/windows/flutter_windows_3.44.9-stable.zip"
$FLUTTER_ARCHIVE = "flutter_windows_3.44.9-stable.zip"

$PG_VERSION = "14.15"
$PG_URL = "https://get.enterprisedb.com/postgresql/postgresql-14.15-1-windows-x64-binaries.zip"
$PG_ARCHIVE = "postgresql-14.15-1-windows-x64-binaries.zip"

$POSTGIS_VERSION = "3.6.1"
$POSTGIS_URL = "https://download.osgeo.org/postgis/windows/pg14/postgis-bundle-pg14-3.6.1x64.zip"
$POSTGIS_FALLBACK_URLS = @(
    "https://ftp.osuosl.org/pub/osgeo/download/postgis/windows/pg14/postgis-bundle-pg14-3.6.1x64.zip"
)
$POSTGIS_ARCHIVE = "postgis-bundle-pg14-3.6.1x64.zip"

# Bat TLS 1.2 cho PowerShell 5.1 khi tai tu GitHub/Node/Google/OSGeo
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ProgressPreference = "SilentlyContinue"

# ==============================================================================
# KIEM TRA DAU VAO O BIEN (S1/S2/S10)
# ==============================================================================
if ($PSBoundParameters.ContainsKey("EvnRoot") -and [string]::IsNullOrWhiteSpace($EvnRoot)) {
    throw "[SETUP] Tham so -EvnRoot khong duoc rong hoac chi chua khoang trang."
}
if ($PgPort -lt 1024 -or $PgPort -gt 65535) {
    throw "[SETUP] Tham so -PgPort=$PgPort ngoai khoang hop le [1024..65535]."
}

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
if (-not $EvnRoot) {
    $EvnRoot = Join-Path $ProjectRoot "evn"
} else {
    $EvnRoot = [System.IO.Path]::GetFullPath($EvnRoot)
}

if ($ProjectRoot -match "\s") {
    throw "[SETUP] Duong dan du an khong duoc chua dau cach: $ProjectRoot"
}
if ($EvnRoot -match "\s") {
    throw "[SETUP] Duong dan evn\ khong duoc chua dau cach: $EvnRoot"
}
if (-not [Environment]::Is64BitOperatingSystem) {
    throw "[SETUP] Chi ho tro Windows 64-bit (x64)."
}

# ==============================================================================
# HAM TIEN ICH AN TOAN CHO POWERSHELL 5.1
# ==============================================================================

function Write-Utf8NoBom {
    <#
    .SYNOPSIS
        Ghi chuoi ra file UTF-8 khong BOM.
    .DESCRIPTION
        Tranh BOM 3 byte cua Set-Content -Encoding UTF8 lam hong --pwfile cua initdb va cac file .ini/.json.
    #>
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Content
    )
    $parent = Split-Path -Parent $Path
    if ($parent -and (-not (Test-Path $parent))) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($Path, $Content, $utf8NoBom)
}

function Invoke-Native {
    <#
    .SYNOPSIS
        Goi lenh native an toan tren PowerShell 5.1, khong vo vi stderr va kiem tra $LASTEXITCODE.
    .PARAMETER FilePath
        Duong dan file thuc thi hoac ten lenh trong PATH.
    .PARAMETER Arguments
        Mang tham so (khong noi chuoi shell de tranh command injection S3).
    .PARAMETER WorkingDirectory
        Thu muc lam viec tuy chon.
    #>
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [string[]]$Arguments = @(),
        [string]$WorkingDirectory = ""
    )
    $prevPref = $ErrorActionPreference
    $pushed = $false
    try {
        if ($WorkingDirectory) {
            Push-Location $WorkingDirectory
            $pushed = $true
        }
        # PS 5.1 coi moi dong ghi ra stderr cua lenh native la terminating error khi ErrorActionPreference=Stop
        $ErrorActionPreference = "Continue"
        & $FilePath @Arguments
        $code = $LASTEXITCODE
        if ($code -ne 0) {
            throw "[SETUP] Lenh that bai (exit $code): $FilePath $($Arguments -join ' ')"
        }
    } finally {
        if ($pushed) { Pop-Location }
        $ErrorActionPreference = $prevPref
    }
}

function Move-ItemWithRetry {
    <#
    .SYNOPSIS
        Di chuyen thu muc/file voi co che thu lai 5 lan de vuot qua khoa tam thoi cua Windows Defender.
    #>
    param(
        [Parameter(Mandatory = $true)][string]$Source,
        [Parameter(Mandatory = $true)][string]$Destination,
        [int]$MaxAttempts = 5
    )
    for ($attempt = 1; $attempt -le $MaxAttempts; $attempt++) {
        try {
            if (Test-Path $Destination) {
                Remove-Item -Path $Destination -Recurse -Force
            }
            Move-Item -Path $Source -Destination $Destination -Force
            return
        } catch {
            if ($attempt -ge $MaxAttempts) {
                throw "[SETUP] Khong the di chuyen '$Source' -> '$Destination' sau $MaxAttempts lan thu: $($_.Exception.Message)"
            }
            Start-Sleep -Seconds ($attempt * 2)
        }
    }
}

function Test-ArchiveIntegrity {
    <#
    .SYNOPSIS
        Kiem tra nhanh tinh toan ven cua file nen .zip hoac .tar.gz (ke ca file tam .part).
    .DESCRIPTION
        Ngan chan loi "tar.exe: Damaged Zip archive" do file cache bi dut quang, trang HTML loi,
        hoac tai tiep (-C -) bi lech byte.
        - Voi .zip: mo bang .NET ZipFile.OpenRead de xac minh End-Of-Central-Directory va danh sach entry
          trong vai mili-giay (khong giai nen toan bo ~1GB).
        - Voi .tar.gz/.tgz: kiem tra 2 byte magic gzip (0x1F 0x8B) va chay tar.exe -tzf.
    .PARAMETER ArchivePath
        Duong dan file nen can kiem tra (ho tro duoi .part).
    .OUTPUTS
        [bool] Tra ve $true neu file hop le va khong rong, $false neu thieu/nho <= 1KB/hong cau truc.
    #>
    param(
        [Parameter(Mandatory = $true)][string]$ArchivePath
    )
    if ([string]::IsNullOrWhiteSpace($ArchivePath) -or (-not (Test-Path -LiteralPath $ArchivePath -PathType Leaf))) {
        return $false
    }
    if ((Get-Item -LiteralPath $ArchivePath).Length -le 1024) {
        return $false
    }

    # Loai bo hau to .part (neu co) de nhan dien dung dinh dang file nen goc
    $logicalPath = $ArchivePath -replace "\.part$", ""

    if ($logicalPath -like "*.zip") {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $zip = $null
        try {
            $zip = [System.IO.Compression.ZipFile]::OpenRead($ArchivePath)
            return ($zip.Entries.Count -gt 0)
        } catch {
            return $false
        } finally {
            if ($null -ne $zip) {
                $zip.Dispose()
            }
        }
    }

    if (($logicalPath -like "*.tar.gz") -or ($logicalPath -like "*.tgz")) {
        $fs = $null
        try {
            $fs = [System.IO.File]::OpenRead($ArchivePath)
            $magic = New-Object byte[] 2
            $readCount = $fs.Read($magic, 0, 2)
            if (($readCount -lt 2) -or ($magic[0] -ne 0x1F) -or ($magic[1] -ne 0x8B)) {
                return $false
            }
        } catch {
            return $false
        } finally {
            if ($null -ne $fs) {
                $fs.Dispose()
            }
        }

        $tarExe = Get-Command tar.exe -ErrorAction SilentlyContinue
        if ($tarExe) {
            $prevEap = $ErrorActionPreference
            try {
                $ErrorActionPreference = "Continue"
                & $tarExe.Source -tzf $ArchivePath *> $null
                return ($LASTEXITCODE -eq 0)
            } finally {
                $ErrorActionPreference = $prevEap
            }
        }
        return $true
    }

    return $true
}

function Invoke-SafeDownload {
    <#
    .SYNOPSIS
        Tai tep qua HTTPS vao file .part, xac minh tinh toan ven file nen roi doi ten nguyen tu; ho tro chuyen mirror du phong.
    .DESCRIPTION
        Uu tien curl.exe (co san Win10 1803+) vi nhanh hon nhieu so voi Invoke-WebRequest tren PS 5.1.
        Tu dong phat hien va xoa file cache hong truoc khi dung; chi dung -C - tren URL chinh khi khong bat
        -ForceFresh va da co san .part. Neu URL chinh gap loi mang/502/500 hoac tep tai ve hong, xoa .part
        va tu dong thu lan luot cac URL trong -FallbackUrls (khong dung -C - giua cac mirror khac nhau).
    .PARAMETER Url
        URL HTTPS nguon chinh can tai.
    .PARAMETER OutFile
        Duong dan file dich trong thu muc cache.
    .PARAMETER ForceFresh
        Khi bat, xoa bo cache/.part cu va tai lai sach tu byte 0 (khong dung -C -).
    .PARAMETER FallbackUrls
        Danh sach URL mirror du phong chinh thuc se duoc thu tuan tu neu URL chinh that bai.
    #>
    param(
        [Parameter(Mandatory = $true)][string]$Url,
        [Parameter(Mandatory = $true)][string]$OutFile,
        [switch]$ForceFresh,
        [string[]]$FallbackUrls = @()
    )
    $partFile = "$OutFile.part"

    if ($ForceFresh) {
        if (Test-Path -LiteralPath $OutFile) {
            Remove-Item -LiteralPath $OutFile -Force -ErrorAction SilentlyContinue
        }
        if (Test-Path -LiteralPath $partFile) {
            Remove-Item -LiteralPath $partFile -Force -ErrorAction SilentlyContinue
        }
    } elseif (Test-Path -LiteralPath $OutFile) {
        if (Test-ArchiveIntegrity -ArchivePath $OutFile) {
            Write-Host "[*] Da co san file cache: $OutFile"
            return
        }
        Write-Warning "[SETUP] Phat hien file cache bi hong hoac chua day du, dang xoa de tai lai sach: $OutFile"
        Remove-Item -LiteralPath $OutFile -Force -ErrorAction SilentlyContinue
        if (Test-Path -LiteralPath $partFile) {
            Remove-Item -LiteralPath $partFile -Force -ErrorAction SilentlyContinue
        }
    }

    $parent = Split-Path -Parent $OutFile
    if (-not (Test-Path $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }

    $candidateUrls = @($Url)
    foreach ($fb in $FallbackUrls) {
        if (-not [string]::IsNullOrWhiteSpace($fb)) {
            $candidateUrls += $fb
        }
    }

    $curlExe = Get-Command curl.exe -ErrorAction SilentlyContinue
    $lastError = $null

    for ($i = 0; $i -lt $candidateUrls.Count; $i++) {
        $currentUrl = $candidateUrls[$i]
        $isMirror = ($i -gt 0)
        Write-Host "[*] Dang tai $currentUrl ..."
        try {
            if ($curlExe) {
                $curlArgs = @("-fL", "--connect-timeout", "20", "--retry", "3", "--retry-delay", "3")
                # Chi resume (-C -) tren URL chinh khi khong bat ForceFresh va da co .part; khong resume cheo mirror
                if ((-not $ForceFresh) -and (-not $isMirror) -and (Test-Path -LiteralPath $partFile)) {
                    $curlArgs += @("-C", "-")
                }
                $curlArgs += @("-o", $partFile, $currentUrl)
                Invoke-Native -FilePath $curlExe.Source -Arguments $curlArgs
            } else {
                Invoke-WebRequest -Uri $currentUrl -OutFile $partFile -UseBasicParsing
            }

            if (-not (Test-ArchiveIntegrity -ArchivePath $partFile)) {
                throw "[SETUP] Tep tai ve bi rong hoac hong (kiem tra toan ven that bai): $currentUrl"
            }
            Move-Item -LiteralPath $partFile -Destination $OutFile -Force
            return
        } catch {
            $lastError = $_
            if (Test-Path -LiteralPath $partFile) {
                Remove-Item -LiteralPath $partFile -Force -ErrorAction SilentlyContinue
            }
            if ($i -lt ($candidateUrls.Count - 1)) {
                Write-Warning "[SETUP] Tai that bai tu '$currentUrl' ($($_.Exception.Message)). Dang chuyen sang mirror du phong ($($i + 2)/$($candidateUrls.Count))..."
            }
        }
    }

    throw $lastError
}

function Expand-PortableArchive {
    <#
    .SYNOPSIS
        Giai nen file .tar.gz hoac .zip vao thu muc tam cung o dia roi doi ten nguyen tu vao $DestDir.
    .DESCRIPTION
        Uu tien tar.exe (bsdtar Win10+) de chiu duong dan dai cua Flutter/SDK; fallback Expand-Archive cho .zip.
        Don dep thu muc tam o moi nhanh loi (S10).
    #>
    param(
        [Parameter(Mandatory = $true)][string]$ArchivePath,
        [Parameter(Mandatory = $true)][string]$DestDir,
        [bool]$StripTopDir = $true
    )
    $tmpDir = "$DestDir.tmp-$PID"
    if (Test-Path $tmpDir) { Remove-Item -Path $tmpDir -Recurse -Force }
    New-Item -ItemType Directory -Path $tmpDir -Force | Out-Null

    try {
        $tarExe = Get-Command tar.exe -ErrorAction SilentlyContinue
        if ($tarExe) {
            Invoke-Native -FilePath $tarExe.Source -Arguments @("-xf", $ArchivePath, "-C", $tmpDir)
        } elseif ($ArchivePath -like "*.zip") {
            Expand-Archive -Path $ArchivePath -DestinationPath $tmpDir -Force
        } else {
            throw "[SETUP] Can tar.exe de giai nen file: $ArchivePath"
        }

        $srcDir = $tmpDir
        if ($StripTopDir) {
            $firstDir = Get-ChildItem -Path $tmpDir -Directory | Select-Object -First 1
            if (-not $firstDir) {
                throw "[SETUP] Cau truc file nen khong hop le (khong co thu muc goc): $ArchivePath"
            }
            $srcDir = $firstDir.FullName
        }

        Move-ItemWithRetry -Source $srcDir -Destination $DestDir
    } finally {
        if (Test-Path $tmpDir) {
            Remove-Item -Path $tmpDir -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

function Copy-OverlayArchive {
    <#
    .SYNOPSIS
        Giai nen goi bo sung (PostGIS) vao thu muc tam roi chep de vao $DestDir khong xoa file cu.
    #>
    param(
        [Parameter(Mandatory = $true)][string]$ArchivePath,
        [Parameter(Mandatory = $true)][string]$DestDir
    )
    $tmpDir = "$DestDir.overlay-$PID"
    if (Test-Path $tmpDir) { Remove-Item -Path $tmpDir -Recurse -Force }
    New-Item -ItemType Directory -Path $tmpDir -Force | Out-Null

    try {
        $tarExe = Get-Command tar.exe -ErrorAction SilentlyContinue
        if ($tarExe) {
            Invoke-Native -FilePath $tarExe.Source -Arguments @("-xf", $ArchivePath, "-C", $tmpDir)
        } else {
            Expand-Archive -Path $ArchivePath -DestinationPath $tmpDir -Force
        }

        $inner = Get-ChildItem -Path $tmpDir -Directory | Select-Object -First 1
        $srcRoot = if ($inner) { $inner.FullName } else { $tmpDir }
        Copy-Item -Path (Join-Path $srcRoot "*") -Destination $DestDir -Recurse -Force
    } finally {
        if (Test-Path $tmpDir) {
            Remove-Item -Path $tmpDir -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

function Invoke-DownloadAndExtract {
    <#
    .SYNOPSIS
        Tai (hoac tai su dung cache) va giai nen goi portable, tu dong xoa cache hong va tai lai sach 1 lan neu giai nen loi.
    .DESCRIPTION
        Boc quy trinh Invoke-SafeDownload + Expand-PortableArchive/Copy-OverlayArchive voi toi da 2 lan thu:
        - Lan 1: dung cache hop le (neu co) hoac tai moi.
        - Neu giai nen that bai (vi du: zip dung central directory nhung hong CRC payload giua chung),
          xoa sach file cache & .part roi thu tai lai sach bang -ForceFresh dung 1 lan nua (tranh vong lap vo han).
    .PARAMETER Url
        URL nguon cua goi nen.
    .PARAMETER ArchivePath
        Duong dan file cache dich.
    .PARAMETER DestDir
        Thu muc giai nen dich trong evn\.
    .PARAMETER Mode
        "Portable" (giai nen thu muc moi nguyen tu) hoac "Overlay" (chep de bo sung nhu PostGIS).
    .PARAMETER StripTopDir
        Chi ap dung cho Mode="Portable": bo thu muc goc ben trong file nen.
    .PARAMETER FallbackUrls
        Danh sach URL mirror du phong truyen xuong Invoke-SafeDownload.
    #>
    param(
        [Parameter(Mandatory = $true)][string]$Url,
        [Parameter(Mandatory = $true)][string]$ArchivePath,
        [Parameter(Mandatory = $true)][string]$DestDir,
        [ValidateSet("Portable", "Overlay")][string]$Mode = "Portable",
        [bool]$StripTopDir = $true,
        [string[]]$FallbackUrls = @()
    )
    for ($attempt = 1; $attempt -le 2; $attempt++) {
        $forceFresh = ($attempt -gt 1)
        try {
            Invoke-SafeDownload -Url $Url -OutFile $ArchivePath -ForceFresh:$forceFresh -FallbackUrls $FallbackUrls
            if ($Mode -eq "Overlay") {
                Copy-OverlayArchive -ArchivePath $ArchivePath -DestDir $DestDir
            } else {
                Expand-PortableArchive -ArchivePath $ArchivePath -DestDir $DestDir -StripTopDir $StripTopDir
            }
            return
        } catch {
            # Luon don sach file cache hong de lan chay sau khong bao gio ket lai o file cu
            if (Test-Path -LiteralPath $ArchivePath) {
                Remove-Item -LiteralPath $ArchivePath -Force -ErrorAction SilentlyContinue
            }
            $partFile = "$ArchivePath.part"
            if (Test-Path -LiteralPath $partFile) {
                Remove-Item -LiteralPath $partFile -Force -ErrorAction SilentlyContinue
            }
            if ($attempt -ge 2) {
                throw
            }
            Write-Warning "[SETUP] Loi tai/giai nen '$ArchivePath' ($($_.Exception.Message)). Dang xoa cache hong va thu tai lai sach (lan 2/2)..."
        }
    }
}

function Assert-GitAvailable {
    <#
    .SYNOPSIS
        Kiem tra Git for Windows (git.exe) co san tren may (Flutter bat buoc).
    #>
    $gitCmd = Get-Command git.exe -ErrorAction SilentlyContinue
    if ($gitCmd) { return $gitCmd.Source }
    if (Test-Path "C:\Program Files\Git\cmd\git.exe") { return "C:\Program Files\Git\cmd\git.exe" }
    throw "[SETUP] Khong tim thay Git for Windows (git.exe). Vui long cai dat tai https://git-scm.com/download/win roi chay lai CHAY_TAT_CA.bat."
}

function Enable-WindowsHypervisorPlatform {
    <#
    .SYNOPSIS
        Tu dong bat tinh nang Windows Hypervisor Platform (WHPX) qua dism.exe voi hop thoai UAC (quyen Admin).
    .DESCRIPTION
        Tra ve $true neu da bat thanh cong va Windows yeu cau khoi dong lai (exit 0 hoac 3010);
        tra ve $false neu nguoi dung tu choi UAC hoac he thong khong ho tro (khong lam gian doan setup).
    #>
    Write-Host "[6/7] Phat hien may chua bat Windows Hypervisor Platform (WHPX) cho may ao Android."
    Write-Host "      Dang mo hop thoai xin quyen Admin (UAC) de tu dong bat WHPX — vui long bam YES..."
    try {
        $proc = Start-Process -FilePath "dism.exe" `
            -ArgumentList "/online /enable-feature /featurename:HypervisorPlatform /all /norestart" `
            -Verb RunAs -Wait -PassThru
        if ($proc.ExitCode -eq 0 -or $proc.ExitCode -eq 3010) {
            Write-Host "[V] Da tu dong bat Windows Hypervisor Platform (WHPX) thanh cong!"
            Write-Warning "[CAN KHOI DONG LAI] Vui long KHOI DONG LAI MAY (Restart Windows) 1 lan sau khi cai xong, roi bam lai CHAY_TAT_CA.bat de may ao Android hoat dong."
            return $true
        }
        Write-Warning "[CANH BAO WHPX] dism.exe tra ve ma loi $($proc.ExitCode). Vui long bat thu cong 'Windows Hypervisor Platform' trong Turn Windows features on or off va kiem tra ao hoa BIOS (VT-x/AMD-V)."
        return $false
    } catch {
        Write-Warning "[CANH BAO WHPX] Khong the tu dong bat WHPX (nguoi dung bam No hoac thieu quyen Admin): $($_.Exception.Message)"
        Write-Warning "  -> Backend + Web + Database van chay binh thuong. De chay may ao Android, hay bat 'Windows Hypervisor Platform' va khoi dong lai may."
        return $false
    }
}

# ==============================================================================
# BAT DAU QUY TRINH CAI DAT IDEMPOTENT (7 GIAI DOAN)
# ==============================================================================
$DownloadsDir = Join-Path $EvnRoot "cache\downloads"
$PythonDir = Join-Path $EvnRoot "python"
$VenvDir = Join-Path $EvnRoot "venv"
$NodeDir = Join-Path $EvnRoot "node"
$FlutterDir = Join-Path $EvnRoot "flutter"
$PgDir = Join-Path $EvnRoot "postgresql"
$PgDataDir = Join-Path $EvnRoot "pgdata"
$ReadyPath = Join-Path $EvnRoot ".ready"
$whpxRebootRequired = $false

$gitPath = Assert-GitAvailable

Write-Host "=============================================================================="
Write-Host "  [SETUP] PTC1 Portable Environment Bootstrap -> $EvnRoot"
Write-Host "  [SETUP] Git: $gitPath | PG Port: $PgPort | DryRun: $DryRun"
Write-Host "=============================================================================="

if ($DryRun) {
    $steps = @(
        @{ Name = "1. Python $PYTHON_VERSION + venv"; Ready = (Test-Path (Join-Path $VenvDir "Scripts\python.exe")) },
        @{ Name = "2. Node.js $NODE_VERSION + web\node_modules"; Ready = (Test-Path (Join-Path $NodeDir "node.exe")) },
        @{ Name = "3. Flutter $FLUTTER_VERSION + pub get"; Ready = (Test-Path (Join-Path $FlutterDir "bin\flutter.bat")) },
        @{ Name = "4. PostgreSQL $PG_VERSION + PostGIS $POSTGIS_VERSION + pgdata"; Ready = (Test-Path (Join-Path $PgDataDir "PG_VERSION")) },
        @{ Name = "5. .env + DB ptc1_db/ptc1_test_db + init_db + seed images"; Ready = (Test-Path $ReadyPath) },
        @{ Name = "6. OpenJDK 17 + Android SDK + AVD ptc1_lite + tu bat WHPX neu thieu"; Ready = ($SkipAndroidEmu -or (Test-Path (Join-Path $EvnRoot "avd\ptc1_lite.ini"))) },
        @{ Name = "7. Ghi marker evn\.ready"; Ready = (Test-Path $ReadyPath) }
    )
    foreach ($s in $steps) {
        $status = if ($s.Ready) { "BO QUA (da co)" } else { "SE CAI DAT" }
        Write-Host "[DRY-RUN] $($s.Name) -> $status"
    }
    Write-Host "[DRY-RUN] Hoan tat kiem tra ke hoach (khong tai mang, khong ghi dia)."
    exit 0
}

# Tao cac thu muc nen cua evn\
foreach ($dir in @(
    $EvnRoot, $DownloadsDir,
    (Join-Path $EvnRoot "cache\pip"),
    (Join-Path $EvnRoot "cache\npm"),
    (Join-Path $EvnRoot "cache\pub"),
    (Join-Path $EvnRoot "logs")
)) {
    if (-not (Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
}

# ------------------------------------------------------------------------------
# GIAI DOAN 1: Python 3.9.25 + evn\venv + server\requirements.txt
# ------------------------------------------------------------------------------
$PythonExe = Join-Path $PythonDir "python.exe"
if (-not (Test-Path $PythonExe)) {
    Write-Host "[1/7] Dang cai portable Python $PYTHON_VERSION vao $PythonDir ..."
    $pyArchive = Join-Path $DownloadsDir $PYTHON_ARCHIVE
    Invoke-DownloadAndExtract -Url $PYTHON_URL -ArchivePath $pyArchive -DestDir $PythonDir -Mode "Portable" -StripTopDir $true
    if (-not (Test-Path $PythonExe)) {
        throw "[SETUP] Khong tim thay python.exe sau khi giai nen tai $PythonDir"
    }
} else {
    Write-Host "[1/7] Python $PYTHON_VERSION da san sang: $PythonExe"
}

$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "[1/7] Dang tao moi truong ao evn\venv ..."
    Invoke-Native -FilePath $PythonExe -Arguments @("-m", "venv", $VenvDir)
}

# Kiem tra cac thu vien cot loi da cai chua (tranh pip install lai khi da du)
$prevEap = $ErrorActionPreference
$ErrorActionPreference = "Continue"
& $VenvPython -c "import fastapi, sqlmodel, psycopg, geoalchemy2, pytest, PIL" *> $null
$pyImportsOk = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = $prevEap

if (-not $pyImportsOk) {
    $reqFile = Join-Path $ProjectRoot "server\requirements.txt"
    Write-Host "[1/7] Dang cai thu vien Python tu server\requirements.txt ..."
    $env:PIP_CACHE_DIR = Join-Path $EvnRoot "cache\pip"
    $env:PIP_DISABLE_PIP_VERSION_CHECK = "1"
    Invoke-Native -FilePath $VenvPython -Arguments @("-m", "pip", "install", "--upgrade", "pip")
    Invoke-Native -FilePath $VenvPython -Arguments @("-m", "pip", "install", "-r", $reqFile)
} else {
    Write-Host "[1/7] Thu vien Python trong evn\venv da day du."
}

# ------------------------------------------------------------------------------
# GIAI DOAN 2: Node.js v24.14.0 + web\node_modules
# ------------------------------------------------------------------------------
$NodeExe = Join-Path $NodeDir "node.exe"
if (-not (Test-Path $NodeExe)) {
    Write-Host "[2/7] Dang cai portable Node.js $NODE_VERSION vao $NodeDir ..."
    $nodeArchive = Join-Path $DownloadsDir $NODE_ARCHIVE
    Invoke-DownloadAndExtract -Url $NODE_URL -ArchivePath $nodeArchive -DestDir $NodeDir -Mode "Portable" -StripTopDir $true
} else {
    Write-Host "[2/7] Node.js $NODE_VERSION da san sang: $NodeExe"
}

$npmrcPath = Join-Path $NodeDir ".npmrc"
if (-not (Test-Path $npmrcPath)) {
    Write-Utf8NoBom -Path $npmrcPath -Content "cache=$($EvnRoot -replace '\\', '/')/cache/npm`nupdate-notifier=false`n"
}

$webModules = Join-Path $ProjectRoot "web\node_modules"
if ((-not $SkipWebInstall) -and (-not (Test-Path $webModules))) {
    Write-Host "[2/7] Dang cai thu vien Web (npm ci) ..."
    $npmCmd = Join-Path $NodeDir "npm.cmd"
    $env:npm_config_cache = Join-Path $EvnRoot "cache\npm"
    $env:npm_config_userconfig = $npmrcPath
    Invoke-Native -FilePath $npmCmd -Arguments @("ci") -WorkingDirectory (Join-Path $ProjectRoot "web")
} else {
    Write-Host "[2/7] Thu vien web\node_modules da san sang (hoac duoc bo qua)."
}

# ------------------------------------------------------------------------------
# GIAI DOAN 3: Flutter 3.44.9 + flutter pub get
# ------------------------------------------------------------------------------
$FlutterBat = Join-Path $FlutterDir "bin\flutter.bat"
if (-not (Test-Path $FlutterBat)) {
    Write-Host "[3/7] Dang cai portable Flutter $FLUTTER_VERSION vao $FlutterDir (co the mat vai phut) ..."
    $flutterArchive = Join-Path $DownloadsDir $FLUTTER_ARCHIVE
    Invoke-DownloadAndExtract -Url $FLUTTER_URL -ArchivePath $flutterArchive -DestDir $FlutterDir -Mode "Portable" -StripTopDir $true
} else {
    Write-Host "[3/7] Flutter $FLUTTER_VERSION da san sang: $FlutterBat"
}

# ------------------------------------------------------------------------------
# GIAI DOAN 4: PostgreSQL 14.15 + PostGIS 3.6.1 + initdb UTF-8
# ------------------------------------------------------------------------------
$PgCtlExe = Join-Path $PgDir "bin\pg_ctl.exe"
if (-not (Test-Path $PgCtlExe)) {
    Write-Host "[4/7] Dang cai portable PostgreSQL $PG_VERSION vao $PgDir ..."
    $pgArchive = Join-Path $DownloadsDir $PG_ARCHIVE
    Invoke-DownloadAndExtract -Url $PG_URL -ArchivePath $pgArchive -DestDir $PgDir -Mode "Portable" -StripTopDir $true
} else {
    Write-Host "[4/7] PostgreSQL $PG_VERSION da san sang: $PgCtlExe"
}

$PostgisControl = Join-Path $PgDir "share\extension\postgis.control"
if (-not (Test-Path $PostgisControl)) {
    Write-Host "[4/7] Dang cai bo sung PostGIS $POSTGIS_VERSION vao $PgDir ..."
    $postgisArchive = Join-Path $DownloadsDir $POSTGIS_ARCHIVE
    Invoke-DownloadAndExtract -Url $POSTGIS_URL -ArchivePath $postgisArchive -DestDir $PgDir -Mode "Overlay" -FallbackUrls $POSTGIS_FALLBACK_URLS
    if (-not (Test-Path $PostgisControl)) {
        throw "[SETUP] Khong tim thay postgis.control sau khi giai nen PostGIS."
    }
} else {
    Write-Host "[4/7] PostGIS $POSTGIS_VERSION da san sang."
}

$PgVersionFile = Join-Path $PgDataDir "PG_VERSION"
if (-not (Test-Path $PgVersionFile)) {
    Write-Host "[4/7] Dang khoi tao PostgreSQL cluster (UTF-8, locale tieng Viet) tai $PgDataDir ..."
    $initdbExe = Join-Path $PgDir "bin\initdb.exe"
    $pwFile = Join-Path $EvnRoot "logs\.initdb_pw_$PID"
    try {
        # Ghi mat khau UTF-8 khong BOM de initdb khong bi dinh 3 byte BOM vao password
        Write-Utf8NoBom -Path $pwFile -Content "2005"
        Invoke-Native -FilePath $initdbExe -Arguments @(
            "-D", $PgDataDir,
            "-U", "postgres",
            "--pwfile=$pwFile",
            "-E", "UTF8",
            "--locale=English_United States.1252",
            "-A", "scram-sha-256"
        )
    } finally {
        if (Test-Path $pwFile) {
            Remove-Item -Path $pwFile -Force -ErrorAction SilentlyContinue
        }
    }

    $pgConf = Join-Path $PgDataDir "postgresql.conf"
    # Tinh chinh RAM nhe cho local dev (~204 quan, giu max_connections=50 khop SQLAlchemy pool 15+25 - REQ-140)
    $confAppend = @"

# PTC1 isolated evn port & low-RAM tuning (REQ-121, REQ-140)
listen_addresses = '127.0.0.1'
port = $PgPort
max_connections = 50
shared_buffers = 32MB
work_mem = 2MB
maintenance_work_mem = 32MB
max_parallel_workers = 0
max_parallel_workers_per_gather = 0
jit = off
"@
    $existingConf = [System.IO.File]::ReadAllText($pgConf)
    Write-Utf8NoBom -Path $pgConf -Content ($existingConf + $confAppend)
} else {
    Write-Host "[4/7] PostgreSQL cluster evn\pgdata da duoc khoi tao san."
}

# ------------------------------------------------------------------------------
# GIAI DOAN 5: Nap env.ps1, tao .env, khoi tao DB & seed du lieu + anh minh chung
# ------------------------------------------------------------------------------
$dotEnvPath = Join-Path $ProjectRoot ".env"
$dotEnvExample = Join-Path $ProjectRoot ".env.example"
if ((-not (Test-Path $dotEnvPath)) -and (Test-Path $dotEnvExample)) {
    Copy-Item -Path $dotEnvExample -Destination $dotEnvPath -Force
    Write-Host "[5/7] Da tao tep .env tu .env.example."
}

# Nap moi truong co lap tu evn\
. (Join-Path $PSScriptRoot "env.ps1") -EvnRoot $EvnRoot

# Dam bao flutter pub get da chay voi PUB_CACHE trong evn\
$pkgCfgPath = Join-Path $ProjectRoot "mobile\.dart_tool\package_config.json"
$needPubGet = $true
if (Test-Path $pkgCfgPath) {
    $pkgRaw = [System.IO.File]::ReadAllText($pkgCfgPath)
    if (($pkgRaw -match "evn/cache/pub") -and ($pkgRaw -notmatch "D:/flutter|AppData")) {
        $needPubGet = $false
    }
}
if ($needPubGet) {
    Write-Host "[5/7] Dang chay flutter pub get trong mobile\ ..."
    Invoke-Native -FilePath $FlutterBat -Arguments @("pub", "get") -WorkingDirectory (Join-Path $ProjectRoot "mobile")
}

# Khoi dong tam PostgreSQL (neu chua chay) de tao DB & seed
$pgCtlCmd = Join-Path $PSScriptRoot "pg_ctl.cmd"
$startedPgHere = $false
$prevEap = $ErrorActionPreference
$ErrorActionPreference = "Continue"
& $pgCtlCmd status *> $null
$pgAlreadyRunning = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = $prevEap

if (-not $pgAlreadyRunning) {
    Invoke-Native -FilePath $pgCtlCmd -Arguments @("start")
    $startedPgHere = $true
}

try {
    $psqlExe = Join-Path $PgDir "bin\psql.exe"
    foreach ($dbName in @("ptc1_db", "ptc1_test_db")) {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        $exists = (& $psqlExe -h 127.0.0.1 -p $PgPort -U postgres -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = '$dbName';" 2>$null) -join ""
        $ErrorActionPreference = $prevEap
        if ($exists.Trim() -ne "1") {
            Write-Host "[5/7] Dang tao database $dbName ..."
            Invoke-Native -FilePath $psqlExe -Arguments @("-h", "127.0.0.1", "-p", "$PgPort", "-U", "postgres", "-d", "postgres", "-c", "CREATE DATABASE $dbName;")
        }
        Invoke-Native -FilePath $psqlExe -Arguments @("-h", "127.0.0.1", "-p", "$PgPort", "-U", "postgres", "-d", $dbName, "-c", "CREATE EXTENSION IF NOT EXISTS postgis;")
    }

    # Kiem tra xem ptc1_db da co du lieu restaurants chua
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $restCount = (& $psqlExe -h 127.0.0.1 -p $PgPort -U postgres -d ptc1_db -tAc "SELECT CASE WHEN to_regclass('public.restaurants') IS NULL THEN 0 ELSE (SELECT count(*) FROM restaurants) END;" 2>$null) -join ""
    $ErrorActionPreference = $prevEap

    if ([int]($restCount.Trim() -replace "[^\d]", "0") -eq 0) {
        Write-Host "[5/7] Dang khoi tao bang & seed du lieu goc (init_database) ..."
        Invoke-Native -FilePath $VenvPython -Arguments @("-c", "from server.app.dbs.init_db import init_database; init_database()") -WorkingDirectory $ProjectRoot
    } else {
        Write-Host "[5/7] Database ptc1_db da co san $($restCount.Trim()) quan an."
    }

    # Seed anh minh chung chung chi neu chua co
    $proofsDir = Join-Path $ProjectRoot "uploads\license-proofs"
    $hasProofs = (Test-Path $proofsDir) -and ((Get-ChildItem -Path $proofsDir -File -ErrorAction SilentlyContinue | Measure-Object).Count -gt 0)
    if ((-not $SkipSeedImages) -and (-not $hasProofs)) {
        Write-Host "[5/7] Dang sinh anh minh chung chung chi mau (seed_license_proof_images) ..."
        Invoke-Native -FilePath $VenvPython -Arguments @("-m", "scripts.seed.seed_license_proof_images") -WorkingDirectory $ProjectRoot
    }
} finally {
    if ($startedPgHere) {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        & $pgCtlCmd stop *> $null
        $ErrorActionPreference = $prevEap
    }
}

# ------------------------------------------------------------------------------
# GIAI DOAN 6: OpenJDK 17 + Android SDK + AVD ptc1_lite (tai dung setup_android_emu.ps1)
# ------------------------------------------------------------------------------
$JavaExe = Join-Path $EvnRoot "java\bin\java.exe"
$EmuExe = Join-Path $EvnRoot "android-sdk\emulator\emulator.exe"
$AvdIni = Join-Path $EvnRoot "avd\ptc1_lite.ini"

if (-not $SkipAndroidEmu) {
    if ((-not (Test-Path $JavaExe)) -or (-not (Test-Path $EmuExe)) -or (-not (Test-Path $AvdIni))) {
        Write-Host "[6/7] Dang cai dat OpenJDK 17 + Android SDK + may ao ptc1_lite ..."
        & (Join-Path $PSScriptRoot "setup_android_emu.ps1")
    } else {
        Write-Host "[6/7] OpenJDK 17 + Android SDK + AVD ptc1_lite da san sang."
    }

    # Kiem tra WHPX va tu dong mo UAC bat WHPX neu chua bat (tru khi co -SkipWhpxEnable)
    if (Test-Path $EmuExe) {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        $accelOut = (& $EmuExe -accel-check 2>&1) -join "`n"
        $ErrorActionPreference = $prevEap
        if ($accelOut -notmatch "is installed and usable") {
            if ($SkipWhpxEnable) {
                Write-Warning "[CANH BAO WHPX] May nay chua bat Windows Hypervisor Platform (WHPX) (bo qua tu dong bat theo -SkipWhpxEnable)."
            } else {
                $whpxRebootRequired = Enable-WindowsHypervisorPlatform
            }
        }
    }
} else {
    Write-Host "[6/7] Bo qua cai dat Android Emulator theo co -SkipAndroidEmu."
}

# ------------------------------------------------------------------------------
# GIAI DOAN 7: Ghi tep dau evn\.ready (UTF-8 khong BOM, khop verify_env.ps1)
# ------------------------------------------------------------------------------
$npmActualVer = ""
try {
    $npmActualVer = ((& (Join-Path $NodeDir "npm.cmd") --version 2>$null) -join "").Trim()
} catch {
    $npmActualVer = "11.9.0"
}
if (-not $npmActualVer) { $npmActualVer = "11.9.0" }

$readyPayload = [ordered]@{
    schema_version = 1
    evn_root       = $EvnRoot.ToLowerInvariant()
    pg_port        = $PgPort
    components     = [ordered]@{
        python     = $PYTHON_VERSION
        node       = $NODE_VERSION
        npm        = $npmActualVer
        flutter    = $FLUTTER_VERSION
        dart       = $DART_VERSION
        postgresql = $PG_VERSION
        postgis    = $POSTGIS_VERSION
    }
    created_at     = (Get-Date -Format "yyyy-MM-ddTHH:mm:sszzz")
}

if (-not (Test-Path $ReadyPath)) {
    Write-Utf8NoBom -Path $ReadyPath -Content ($readyPayload | ConvertTo-Json -Depth 5)
    Write-Host "[7/7] Da ghi tep dau $ReadyPath"
} else {
    Write-Host "[7/7] Tep dau $ReadyPath da ton tai."
}

Write-Host "=============================================================================="
Write-Host "  [V] HOAN TAT CAI DAT MOI TRUONG PORTABLE PTC1 TRONG evn\ !"
if ($whpxRebootRequired) {
    Write-Host "  [!] LUU Y: WHPX vua duoc tu dong bat. Hay KHOI DONG LAI MAY 1 lan"
    Write-Host "      roi bam lai CHAY_TAT_CA.bat de may ao Android hoat dong."
}
Write-Host "=============================================================================="
exit 0
