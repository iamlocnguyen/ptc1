param(
    [string]$EvnRoot = "",
    [switch]$KeepPgRunning
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
if (-not $EvnRoot) {
    $EvnRoot = Join-Path $ProjectRoot "evn"
}

. (Join-Path $PSScriptRoot "env.ps1") -EvnRoot $EvnRoot

$readyPath = Join-Path $EvnRoot ".ready"
if (-not (Test-Path $readyPath)) {
    throw "[VERIFY] Missing marker file: $readyPath"
}
$readyJson = Get-Content -Path $readyPath -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not $readyJson.schema_version) {
    throw "[VERIFY] Invalid .ready JSON schema"
}

$pyCfg = Get-Content -Path (Join-Path $EvnRoot "venv\pyvenv.cfg") -Raw -Encoding UTF8
$expectedHome = (Join-Path $EvnRoot "python")
if ($pyCfg -notmatch [regex]::Escape($expectedHome)) {
    throw "[VERIFY] venv pyvenv.cfg home does not match $expectedHome"
}

$pyVer = (& python --version 2>&1) -join " "
if ($pyVer -notmatch "3\.9\.25") {
    throw "[VERIFY] Unexpected Python version: $pyVer"
}
& python -c "import fastapi, sqlmodel, psycopg, geoalchemy2, pytest; print('PY_IMPORTS_OK')"
if ($LASTEXITCODE -ne 0) { throw "[VERIFY] Python dependency import failed" }

$nodeVer = (& node --version 2>&1) -join " "
if ($nodeVer -notmatch "v24\.") {
    throw "[VERIFY] Unexpected Node version: $nodeVer"
}
$npmVer = (& npm --version 2>&1) -join " "
Write-Host "[VERIFY] Node=$nodeVer npm=$npmVer"

$flutterVer = (& flutter --version 2>&1 | Select-Object -First 1)
if ($flutterVer -notmatch "3\.44\.9") {
    throw "[VERIFY] Unexpected Flutter version: $flutterVer"
}
Write-Host "[VERIFY] $flutterVer"

$pkgCfgPath = Join-Path $ProjectRoot "mobile\.dart_tool\package_config.json"
if (Test-Path $pkgCfgPath) {
    $pkgCfg = Get-Content -Path $pkgCfgPath -Raw -Encoding UTF8
    if ($pkgCfg -match "D:/flutter|AppData") {
        throw "[VERIFY] mobile/.dart_tool/package_config.json still references global paths"
    }
}

$startedHere = $false
& (Join-Path $PSScriptRoot "pg_ctl.cmd") status *> $null
if ($LASTEXITCODE -ne 0) {
    & (Join-Path $PSScriptRoot "pg_ctl.cmd") start
    if ($LASTEXITCODE -ne 0) { throw "[VERIFY] Failed to start evn PostgreSQL" }
    $startedHere = $true
}

try {
    $pgOut = & psql -h 127.0.0.1 -p $env:PTC1_PG_PORT -U postgres -d ptc1_db -tAc "SELECT PostGIS_Version(), ST_AsText(ST_Transform(ST_SetSRID(ST_MakePoint(105.9387, 21.0046), 4326), 3857)), count(*) FROM restaurants;"
    if ($LASTEXITCODE -ne 0) { throw "[VERIFY] PostGIS smoke query on ptc1_db failed" }
    $testPgOut = & psql -h 127.0.0.1 -p $env:PTC1_PG_PORT -U postgres -d ptc1_test_db -tAc "SELECT PostGIS_Version();"
    if ($LASTEXITCODE -ne 0) { throw "[VERIFY] PostGIS smoke query on ptc1_test_db failed" }
    $localeOut = & python -c "import os, psycopg; dsn = os.environ['DATABASE_URL'].replace('postgresql+psycopg://', 'postgresql://'); c = psycopg.connect(dsn); r = c.execute('SELECT lower(%s)', ('\u0110\u1ed3 u\u1ed1ng',)).fetchone()[0]; assert r == '\u0111\u1ed3 u\u1ed1ng', r; print('LOCALE_UTF8_OK')"
    if ($LASTEXITCODE -ne 0) { throw "[VERIFY] PostgreSQL Vietnamese UTF-8 locale check failed" }
    Write-Host "[VERIFY] PG/PostGIS ptc1_db: $pgOut | ptc1_test_db: $testPgOut | $localeOut"
} finally {
    if ($startedHere -and (-not $KeepPgRunning)) {
        & (Join-Path $PSScriptRoot "pg_ctl.cmd") stop
    }
}

Write-Host "[VERIFY] ALL_EVN_CHECKS_PASSED"
