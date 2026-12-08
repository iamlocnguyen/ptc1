@echo off
chcp 65001 >nul
title [PTC1] DUNG TOAN BO HE THONG
cls
echo ==============================================================================
echo                 DUNG TOAN BO HE THONG PTC1 (SERVER + WEB + MOBILE + DB)
echo ==============================================================================
echo.

echo [*] Dang tim va dung cac tien trinh Backend (Port 8001)...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8001 ^| findstr LISTENING') do (
    taskkill /F /T /PID %%a >nul 2>&1
)

echo [*] Dang tim va dung cac tien trinh Web Client (Port 5174)...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :5174 ^| findstr LISTENING') do (
    taskkill /F /T /PID %%a >nul 2>&1
)

echo [*] Dang tim va dung cac tien trinh Flutter Mobile (Port 3000)...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :3000 ^| findstr LISTENING') do (
    taskkill /F /T /PID %%a >nul 2>&1
)

echo [*] Dang don dep cac tien trinh dart...
taskkill /F /IM dart.exe >nul 2>&1
taskkill /F /IM dartvm.exe >nul 2>&1

if exist "%~dp0evn\android-sdk\platform-tools\adb.exe" (
    echo [*] Dang dung may ao Android Emulator trong evn\...
    "%~dp0evn\android-sdk\platform-tools\adb.exe" emu kill >nul 2>&1
    "%~dp0evn\android-sdk\platform-tools\adb.exe" kill-server >nul 2>&1
)
taskkill /F /IM qemu-system-x86_64.exe >nul 2>&1

if exist "%~dp0scripts\env\pg_ctl.cmd" (
    echo [*] Dang dung PostgreSQL trong evn\pgdata...
    call "%~dp0scripts\env\pg_ctl.cmd" stop >nul 2>&1
)

echo.
echo ==============================================================================
echo [V] DA DUNG TOAN BO HE THONG THANH CONG!
echo ==============================================================================
echo.
timeout /t 2 >nul
