@echo off
rem Do NOT use setlocal: callers `call` this script to inherit evn\ environment variables.
set "PTC1_ROOT=%~dp0..\.."
for %%I in ("%PTC1_ROOT%") do set "PTC1_ROOT=%%~fI"
set "PTC1_EVN=%PTC1_ROOT%\evn"
set "PTC1_PG_PORT=54314"

if not "%PTC1_ROOT%"=="%PTC1_ROOT: =%" (
    echo [ENV] Error: Project path contains spaces: %PTC1_ROOT%
    exit /b 2
)

if not exist "%PTC1_EVN%\python\python.exe" (
    echo [ENV] Error: Missing Python runtime at %PTC1_EVN%\python\python.exe
    exit /b 1
)
if not exist "%PTC1_EVN%\venv\Scripts\python.exe" (
    echo [ENV] Error: Missing Python venv at %PTC1_EVN%\venv\Scripts\python.exe
    exit /b 1
)
if not exist "%PTC1_EVN%\node\node.exe" (
    echo [ENV] Error: Missing Node.js runtime at %PTC1_EVN%\node\node.exe
    exit /b 1
)
if not exist "%PTC1_EVN%\flutter\bin\flutter.bat" (
    echo [ENV] Error: Missing Flutter SDK at %PTC1_EVN%\flutter\bin\flutter.bat
    exit /b 1
)
if not exist "%PTC1_EVN%\postgresql\bin\pg_ctl.exe" (
    echo [ENV] Error: Missing PostgreSQL runtime at %PTC1_EVN%\postgresql\bin\pg_ctl.exe
    exit /b 1
)

rem Locate Git for Windows (uu tien portable evn\git\cmd truoc khi tim tren Windows)
set "PTC1_GIT_DIR="
if exist "%PTC1_EVN%\git\cmd\git.exe" set "PTC1_GIT_DIR=%PTC1_EVN%\git\cmd\"
if not defined PTC1_GIT_DIR (
    for /f "delims=" %%G in ('where git.exe 2^>nul') do if not defined PTC1_GIT_DIR set "PTC1_GIT_DIR=%%~dpG"
)
if not defined PTC1_GIT_DIR (
    if exist "C:\Program Files\Git\cmd\git.exe" set "PTC1_GIT_DIR=C:\Program Files\Git\cmd\"
)
if not defined PTC1_GIT_DIR (
    echo [ENV] Error: Git for Windows not found. Flutter requires git.exe.
    exit /b 3
)

rem Strip inherited global runtime variables so only evn\ is used
for %%V in (PYTHONHOME PYTHONPATH VIRTUAL_ENV PGDATA PGHOST PGPORT PGSERVICE PGSERVICEFILE PGUSER PGDATABASE PGPASSFILE FLUTTER_ROOT DART_SDK NODE_PATH npm_config_prefix PUB_CACHE JAVA_HOME ANDROID_HOME ANDROID_SDK_ROOT ANDROID_AVD_HOME ANDROID_USER_HOME GRADLE_USER_HOME) do set "%%V="

set "PATH=%PTC1_EVN%\venv\Scripts;%PTC1_EVN%\node;%PTC1_EVN%\flutter\bin;%PTC1_EVN%\postgresql\bin;%SystemRoot%\System32;%SystemRoot%;%SystemRoot%\System32\Wbem;%SystemRoot%\System32\WindowsPowerShell\v1.0;%PTC1_GIT_DIR%"
if exist "%PTC1_EVN%\java\bin" set "PATH=%PTC1_EVN%\java\bin;%PATH%"
if exist "%PTC1_EVN%\android-sdk\cmdline-tools\latest\bin" set "PATH=%PTC1_EVN%\android-sdk\cmdline-tools\latest\bin;%PATH%"
if exist "%PTC1_EVN%\android-sdk\platform-tools" set "PATH=%PTC1_EVN%\android-sdk\platform-tools;%PATH%"
if exist "%PTC1_EVN%\android-sdk\emulator" set "PATH=%PTC1_EVN%\android-sdk\emulator;%PATH%"

rem Python + venv
set "VIRTUAL_ENV=%PTC1_EVN%\venv"
set "PYTHONNOUSERSITE=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PIP_CACHE_DIR=%PTC1_EVN%\cache\pip"
set "PIP_CONFIG_FILE=NUL"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"

rem Node.js + npm
set "npm_config_cache=%PTC1_EVN%\cache\npm"
set "npm_config_userconfig=%PTC1_EVN%\node\.npmrc"
set "npm_config_update_notifier=false"

rem Flutter + Dart + Portable Android SDK / OpenJDK 17 (REQ-138)
set "FLUTTER_ROOT=%PTC1_EVN%\flutter"
set "PUB_CACHE=%PTC1_EVN%\cache\pub"
set "FLUTTER_SUPPRESS_ANALYTICS=true"
set "CI_DISABLE_ANALYTICS=1"
set "JAVA_HOME=%PTC1_EVN%\java"
set "ANDROID_HOME=%PTC1_EVN%\android-sdk"
set "ANDROID_SDK_ROOT=%PTC1_EVN%\android-sdk"
set "ANDROID_AVD_HOME=%PTC1_EVN%\avd"
set "ANDROID_USER_HOME=%PTC1_EVN%\cache\android"
set "GRADLE_USER_HOME=%PTC1_EVN%\cache\gradle"

rem Scoped Git safe.directory and longpaths for evn\flutter (avoids modifying ~/.gitconfig)
set "GIT_CONFIG_COUNT=2"
set "GIT_CONFIG_KEY_0=safe.directory"
set "GIT_CONFIG_VALUE_0=%PTC1_EVN:\=/%/flutter"
set "GIT_CONFIG_KEY_1=core.longpaths"
set "GIT_CONFIG_VALUE_1=true"

rem PostgreSQL 14 + PostGIS 3.6.1
set "PGDATA=%PTC1_EVN%\pgdata"
set "PGHOST=127.0.0.1"
set "PGPORT=%PTC1_PG_PORT%"
set "PGUSER=postgres"
set "PGPASSWORD=2005"
set "PGLOCALEDIR=%PTC1_EVN%\postgresql\share\locale"
set "PGSYSCONFDIR=%PTC1_EVN%\postgresql\etc"
set "GDAL_DATA=%PTC1_EVN%\postgresql\gdal-data"
set "PROJ_LIB=%PTC1_EVN%\postgresql\share\contrib\postgis-3.6\proj"
set "PROJ_DATA=%PROJ_LIB%"
set "POSTGIS_GDAL_ENABLED_DRIVERS=ENABLE_ALL"
set "DATABASE_URL=postgresql+psycopg://postgres:2005@127.0.0.1:%PTC1_PG_PORT%/ptc1_db"
set "TEST_DATABASE_URL=postgresql+psycopg://postgres:2005@127.0.0.1:%PTC1_PG_PORT%/ptc1_test_db"
exit /b 0
