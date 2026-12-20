@echo off
chcp 65001 >nul
title [PTC1] Backend FastAPI (Port 8001) - evn
cls
echo ==============================================================================
echo             KHOI DONG TOAN BO HE THONG PTC1 (SERVER + WEB + MOBILE)
echo             Su dung 100%% moi truong doc lap trong thu muc evn\
echo ==============================================================================
echo.
cd /d "%~dp0"

:: 0. Tim Windows Terminal (wt.exe) truoc khi env.cmd co lap PATH
set "PTC1_IN_WT=0"
if /I "%~1"=="--in-wt" set "PTC1_IN_WT=1"

set "PTC1_WT_EXE="
for /f "delims=" %%W in ('where wt.exe 2^>nul') do if not defined PTC1_WT_EXE set "PTC1_WT_EXE=%%W"
if not defined PTC1_WT_EXE if exist "%LOCALAPPDATA%\Microsoft\WindowsApps\wt.exe" (
    set "PTC1_WT_EXE=%LOCALAPPDATA%\Microsoft\WindowsApps\wt.exe"
)

:: Neu mo tu Explorer / cmd ngoai Windows Terminal thi chuyen ngay vao 1 cua so WT duy nhat
:: (tranh hien song song 2 cua so: cua so CHAY_TAT_CA.bat + cua so Windows Terminal 4 tab).
if defined PTC1_WT_EXE if not defined WT_SESSION if "%PTC1_IN_WT%"=="0" (
    start "" "%PTC1_WT_EXE%" -w new --title "PTC1 Launcher" --suppressApplicationTitle -d "%~dp0." cmd /c "CHAY_TAT_CA.bat --in-wt"
    exit /b 0
)

:: 0.5. Tu dong cai dat moi truong evn\ neu may moi chua co (REQ-139)
set "PTC1_NEED_SETUP=0"
if not exist "%~dp0evn\.ready" set "PTC1_NEED_SETUP=1"
if not exist "%~dp0evn\python\python.exe" set "PTC1_NEED_SETUP=1"
if not exist "%~dp0evn\venv\Scripts\python.exe" set "PTC1_NEED_SETUP=1"
if not exist "%~dp0evn\node\node.exe" set "PTC1_NEED_SETUP=1"
if not exist "%~dp0evn\flutter\bin\flutter.bat" set "PTC1_NEED_SETUP=1"
if not exist "%~dp0evn\postgresql\bin\pg_ctl.exe" set "PTC1_NEED_SETUP=1"
if not exist "%~dp0evn\pgdata\PG_VERSION" set "PTC1_NEED_SETUP=1"
if not exist "%~dp0evn\avd\ptc1_lite.ini" set "PTC1_NEED_SETUP=1"

if "%PTC1_NEED_SETUP%"=="1" (
    echo [*] Phat hien moi truong evn\ chua day du. Dang tu dong tai va cai dat lan dau...
    echo     ^(Chi tai mot lan duy nhat vao thu muc evn\, cac lan sau se chay thang^)
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\env\setup_evn.ps1"
    if errorlevel 1 (
        echo [X] Tu dong cai dat moi truong evn\ that bai. Vui long kiem tra loi phia tren.
        pause
        exit /b 1
    )
)

:: Dong bo duong dan neu thu muc du an vua duoc copy sang vi tri khac
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\env\relocate_evn.ps1"
if errorlevel 1 (
    echo [X] Khong the dong bo duong dan trong evn\. Vui long kiem tra lai duong dan thu muc.
    pause
    exit /b 1
)

:: Tu dong tao .env tu .env.example neu chua co
if not exist "%~dp0.env" if exist "%~dp0.env.example" (
    copy /Y "%~dp0.env.example" "%~dp0.env" >nul
    echo [*] Da tao tep .env tu .env.example.
)

:: 1. Nap moi truong tu evn\ (Python, Node, Flutter, PostgreSQL + PostGIS)
call "%~dp0scripts\env\env.cmd"
if errorlevel 1 (
    echo [X] Khong the nap moi truong evn\. Vui long kiem tra lai thu muc evn\.
    pause
    exit /b 1
)

:: 2. Khoi dong PostgreSQL 14 + PostGIS trong evn\ (cong 54314)
call "%~dp0scripts\env\pg_ctl.cmd" start
if errorlevel 1 (
    echo [X] Khong the khoi dong PostgreSQL trong evn\pgdata.
    pause
    exit /b 1
)

:: 3. Kiem tra thu vien web node_modules
if not exist "%~dp0web\node_modules" (
    echo [*] Thu vien web\node_modules chua ton tai, dang tien hanh npm ci...
    pushd "%~dp0web"
    call npm ci
    popd
)

:: 4. Kiem tra Windows Terminal de mo cua so rieng cho PTC1 (gom 4 Tab: DB + Backend + Web + Mobile)
if defined PTC1_WT_EXE goto :USE_WT
goto :USE_LEGACY

:USE_WT
:: Neu dang chay ben trong cua so Windows Terminal san co (WT_SESSION hoac --in-wt), gan luon cac Tab vao cua so do (-w 0);
:: khong mo them cua so thu 2. Tab tam PTC1 Launcher (cmd /c) se tu dong dong khi mo xong 4 Tab.
set "PTC1_WT_TARGET=-w new"
set "PTC1_WT_FOCUS=; ft -t 1"
if defined WT_SESSION (
    set "PTC1_WT_TARGET=-w 0"
    set "PTC1_WT_FOCUS="
)
if "%PTC1_IN_WT%"=="1" (
    set "PTC1_WT_TARGET=-w 0"
    set "PTC1_WT_FOCUS=; ft -t 2"
)

echo [*] Phat hien Windows Terminal (%PTC1_WT_EXE%): Dang mo 4 Tab trong 1 cua so duy nhat (%PTC1_WT_TARGET%)...
echo     - Tab 1: PostgreSQL DB (127.0.0.1:%PTC1_PG_PORT% - log: evn\logs\postgres.log)
echo     - Tab 2: Backend FastAPI (Port 8001)
echo     - Tab 3: Web Client Vue 3 (Port 5174 - goi thang Vite, bo npm wrapper)
echo     - Tab 4: Flutter Mobile (Android Emulator - ptc1_lite)

:: Dung --suppressApplicationTitle de giu ten Tab sach se va dung tail_pg_log.py nhe RAM (~12 MB) thay PowerShell
start "" "%PTC1_WT_EXE%" %PTC1_WT_TARGET% ^
    nt --title "PostgreSQL DB (54314)" --suppressApplicationTitle -d "%PTC1_ROOT%" cmd /k "chcp 65001 >nul && call %PTC1_ROOT%\scripts\env\env.cmd && echo [*] PostgreSQL 14 + PostGIS (127.0.0.1:%PTC1_PG_PORT%) [evn\pgdata] && python %PTC1_ROOT%\scripts\env\tail_pg_log.py %PTC1_ROOT%\evn\logs\postgres.log --tail 30" ; ^
    nt --title "Backend API (8001)" --suppressApplicationTitle -d "%PTC1_ROOT%" cmd /k "chcp 65001 >nul && call %PTC1_ROOT%\scripts\env\env.cmd && cd /d %PTC1_ROOT% && echo [*] Dang chay Backend FastAPI tai http://localhost:8001 ... && python -m uvicorn server.app.main:app --reload --host 0.0.0.0 --port 8001" ; ^
    nt --title "Web Client (5174)" --suppressApplicationTitle -d "%PTC1_ROOT%\web" cmd /k "chcp 65001 >nul && call %PTC1_ROOT%\scripts\env\env.cmd && cd /d %PTC1_ROOT%\web && echo [*] Dang chay Vite tai http://localhost:5174 ... && node node_modules\vite\bin\vite.js" ; ^
    nt --title "Mobile App (Android Emu)" --suppressApplicationTitle -d "%PTC1_ROOT%" cmd /k "chcp 65001 >nul && call %PTC1_ROOT%\scripts\env\run_android_emu.cmd" %PTC1_WT_FOCUS%

:: Tu dong mo trinh duyet sau khi mo du 4 Tab
start "" "http://localhost:8001/"
start "" "http://localhost:5174"
exit /b 0

:USE_LEGACY
echo [*] Khong tim thay Windows Terminal, khoi dong 3 cua so rieng biet...
start "PTC1 Web Client (Port 5174)" cmd /k "chcp 65001 >nul & call "%~dp0scripts\env\env.cmd" & cd /d "%~dp0web" & title [PTC1] Web Client (Port 5174) & echo [*] Dang chay Vite Dev Server tai http://localhost:5174 ... & node node_modules\vite\bin\vite.js"
start "PTC1 Mobile App (Android Emulator)" cmd /k "chcp 65001 >nul & title [PTC1] Mobile Client (Android Emulator) & call "%~dp0scripts\env\run_android_emu.cmd""
goto :START_BACKEND

:START_BACKEND
:: 5. Tu dong mo trinh duyet
start "" "http://localhost:8001/"
start "" "http://localhost:5174"

echo.
echo ==============================================================================
echo [V] DANG KHOI CHAY BACKEND TAI TAB NAY (PORT 8001)!
echo     - Database: evn\pgdata (127.0.0.1:%PTC1_PG_PORT%)
echo     - Chuyen sang Tab "Web Client (5174)" de xem Web Vite
echo     - Chuyen sang Tab "Mobile App (Android Emu)" de xem Flutter (tu dong build moi APK --profile)
echo ==============================================================================
echo.

python -m uvicorn server.app.main:app --reload --host 0.0.0.0 --port 8001
pause
