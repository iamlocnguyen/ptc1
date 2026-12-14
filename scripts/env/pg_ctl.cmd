@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "ACTION=%~1"
if /I "%ACTION%"=="" set "ACTION=status"

if /I "%ACTION%"=="start" goto :DO_CALL_ENV
if /I "%ACTION%"=="stop" goto :DO_CALL_ENV
if /I "%ACTION%"=="status" goto :DO_CALL_ENV

echo [PG] Usage: pg_ctl.cmd ^<start^|stop^|status^>
exit /b 2

:DO_CALL_ENV
call "%~dp0env.cmd"
if errorlevel 1 exit /b !ERRORLEVEL!

set "PG_BIN=%PTC1_EVN%\postgresql\bin"
set "PG_LOG=%PTC1_EVN%\logs\postgres.log"

if not exist "%PGDATA%\PG_VERSION" (
    echo [PG] Error: PostgreSQL cluster not initialized at %PGDATA%
    exit /b 1
)

if /I "%ACTION%"=="status" goto :DO_STATUS
if /I "%ACTION%"=="start" goto :DO_START
if /I "%ACTION%"=="stop" goto :DO_STOP

:DO_STATUS
"%PG_BIN%\pg_ctl.exe" -D "%PGDATA%" status
exit /b !ERRORLEVEL!

:DO_START
"%PG_BIN%\pg_ctl.exe" -D "%PGDATA%" status >nul 2>&1
if not errorlevel 1 (
    echo [PG] PostgreSQL in evn\pgdata is already running on 127.0.0.1:%PTC1_PG_PORT%.
    exit /b 0
)

netstat -ano | findstr /R /C:"127\.0\.0\.1:%PTC1_PG_PORT% .*LISTENING" /C:"0\.0\.0\.0:%PTC1_PG_PORT% .*LISTENING" >nul 2>&1
if errorlevel 1 goto :START_NOW

echo [PG] Error: Port %PTC1_PG_PORT% is already in use by another process. Aborting start.
exit /b 1

:START_NOW
if not exist "%PTC1_EVN%\logs" mkdir "%PTC1_EVN%\logs" >nul 2>&1
echo [PG] Starting PostgreSQL 14 in %PGDATA% on 127.0.0.1:%PTC1_PG_PORT%...
set "PG_PY=%PTC1_EVN%\python\python.exe"
if not exist "%PG_PY%" set "PG_PY=%PTC1_EVN%\venv\Scripts\python.exe"
if not exist "%PG_PY%" goto :START_DIRECT
if not exist "%~dp0launch_detached.py" goto :START_DIRECT
"%PG_PY%" "%~dp0launch_detached.py" --mode detached --wait -- "%PG_BIN%\pg_ctl.exe" -D "%PGDATA%" -l "%PG_LOG%" -w -t 60 start
goto :START_CHECK

:START_DIRECT
"%PG_BIN%\pg_ctl.exe" -D "%PGDATA%" -l "%PG_LOG%" -w -t 60 start

:START_CHECK
if errorlevel 1 (
    echo [PG] Error: Failed to start PostgreSQL. See %PG_LOG%
    exit /b 1
)
echo [PG] PostgreSQL started on 127.0.0.1:%PTC1_PG_PORT%.
exit /b 0

:DO_STOP
"%PG_BIN%\pg_ctl.exe" -D "%PGDATA%" status >nul 2>&1
if errorlevel 1 (
    echo [PG] PostgreSQL in evn\pgdata is already stopped.
    exit /b 0
)
echo [PG] Stopping PostgreSQL 14 in %PGDATA%...
"%PG_BIN%\pg_ctl.exe" -D "%PGDATA%" -m fast -w -t 30 stop
exit /b !ERRORLEVEL!
