param(
    [string]$EvnRoot = ""
)

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
if (-not $EvnRoot) {
    $EvnRoot = Join-Path $ProjectRoot "evn"
}
$PgPort = "54314"

if ($ProjectRoot -match "\s") {
    throw "[ENV] Project path contains spaces: $ProjectRoot"
}

$RequiredPaths = @(
    (Join-Path $EvnRoot "python\python.exe"),
    (Join-Path $EvnRoot "venv\Scripts\python.exe"),
    (Join-Path $EvnRoot "node\node.exe"),
    (Join-Path $EvnRoot "flutter\bin\flutter.bat"),
    (Join-Path $EvnRoot "postgresql\bin\pg_ctl.exe")
)
foreach ($req in $RequiredPaths) {
    if (-not (Test-Path $req)) {
        throw "[ENV] Missing required runtime file: $req"
    }
}

$portableGitExe = Join-Path $EvnRoot "git\cmd\git.exe"
$gitCmd = Get-Command git.exe -ErrorAction SilentlyContinue
$gitDir = if (Test-Path $portableGitExe) { Split-Path -Parent $portableGitExe } elseif ($gitCmd) { Split-Path -Parent $gitCmd.Source } elseif (Test-Path "C:\Program Files\Git\cmd\git.exe") { "C:\Program Files\Git\cmd" } else { "" }
if (-not $gitDir) {
    throw "[ENV] Git for Windows not found. Flutter requires git.exe."
}

foreach ($var in @(
    "PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "PGDATA", "PGHOST", "PGPORT",
    "PGSERVICE", "PGSERVICEFILE", "PGUSER", "PGDATABASE", "PGPASSFILE",
    "FLUTTER_ROOT", "DART_SDK", "NODE_PATH", "npm_config_prefix", "PUB_CACHE",
    "JAVA_HOME", "ANDROID_HOME", "ANDROID_SDK_ROOT", "ANDROID_AVD_HOME",
    "ANDROID_USER_HOME", "GRADLE_USER_HOME"
)) {
    Remove-Item "Env:$var" -ErrorAction SilentlyContinue
}

$env:PTC1_ROOT = $ProjectRoot
$env:PTC1_EVN = $EvnRoot
$env:PTC1_PG_PORT = $PgPort

$pathEntries = [System.Collections.Generic.List[string]]::new()
foreach ($optionalBin in @(
    (Join-Path $EvnRoot "java\bin"),
    (Join-Path $EvnRoot "android-sdk\cmdline-tools\latest\bin"),
    (Join-Path $EvnRoot "android-sdk\platform-tools"),
    (Join-Path $EvnRoot "android-sdk\emulator")
)) {
    if (Test-Path $optionalBin) {
        $pathEntries.Add($optionalBin)
    }
}
foreach ($coreBin in @(
    (Join-Path $EvnRoot "venv\Scripts"),
    (Join-Path $EvnRoot "node"),
    (Join-Path $EvnRoot "flutter\bin"),
    (Join-Path $EvnRoot "postgresql\bin"),
    "$env:SystemRoot\System32",
    "$env:SystemRoot",
    "$env:SystemRoot\System32\Wbem",
    "$env:SystemRoot\System32\WindowsPowerShell\v1.0",
    $gitDir
)) {
    $pathEntries.Add($coreBin)
}
$env:Path = ($pathEntries -join ";")

$env:VIRTUAL_ENV = Join-Path $EvnRoot "venv"
$env:PYTHONNOUSERSITE = "1"
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PIP_CACHE_DIR = Join-Path $EvnRoot "cache\pip"
$env:PIP_CONFIG_FILE = "NUL"
$env:PIP_DISABLE_PIP_VERSION_CHECK = "1"

$env:npm_config_cache = Join-Path $EvnRoot "cache\npm"
$env:npm_config_userconfig = Join-Path $EvnRoot "node\.npmrc"
$env:npm_config_update_notifier = "false"

$env:FLUTTER_ROOT = Join-Path $EvnRoot "flutter"
$env:PUB_CACHE = Join-Path $EvnRoot "cache\pub"
$env:FLUTTER_SUPPRESS_ANALYTICS = "true"
$env:CI_DISABLE_ANALYTICS = "1"
$env:JAVA_HOME = Join-Path $EvnRoot "java"
$env:ANDROID_HOME = Join-Path $EvnRoot "android-sdk"
$env:ANDROID_SDK_ROOT = Join-Path $EvnRoot "android-sdk"
$env:ANDROID_AVD_HOME = Join-Path $EvnRoot "avd"
$env:ANDROID_USER_HOME = Join-Path $EvnRoot "cache\android"
$env:GRADLE_USER_HOME = Join-Path $EvnRoot "cache\gradle"

$env:GIT_CONFIG_COUNT = "2"
$env:GIT_CONFIG_KEY_0 = "safe.directory"
$env:GIT_CONFIG_VALUE_0 = ($env:FLUTTER_ROOT -replace "\\", "/")
$env:GIT_CONFIG_KEY_1 = "core.longpaths"
$env:GIT_CONFIG_VALUE_1 = "true"

$env:PGDATA = Join-Path $EvnRoot "pgdata"
$env:PGHOST = "127.0.0.1"
$env:PGPORT = $PgPort
$env:PGUSER = "postgres"
$env:PGPASSWORD = "2005"
$env:PGLOCALEDIR = Join-Path $EvnRoot "postgresql\share\locale"
$env:PGSYSCONFDIR = Join-Path $EvnRoot "postgresql\etc"
$env:GDAL_DATA = Join-Path $EvnRoot "postgresql\gdal-data"
$env:PROJ_LIB = Join-Path $EvnRoot "postgresql\share\contrib\postgis-3.6\proj"
$env:PROJ_DATA = $env:PROJ_LIB
$env:POSTGIS_GDAL_ENABLED_DRIVERS = "ENABLE_ALL"
$env:DATABASE_URL = "postgresql+psycopg://postgres:2005@127.0.0.1:$PgPort/ptc1_db"
$env:TEST_DATABASE_URL = "postgresql+psycopg://postgres:2005@127.0.0.1:$PgPort/ptc1_test_db"
