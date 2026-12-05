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

:: 4. Kiem tra Windows Terminal de tao 3 Tab trong cung 1 cua so
where wt >nul 2>&1
if %ERRORLEVEL% equ 0 goto :USE_WT
goto :USE_LEGACY

:USE_WT
echo [*] Phat hien Windows Terminal: Dang mo 3 Tab trong cung 1 cua so duy nhat...
echo     - DB   : PostgreSQL 14 + PostGIS (127.0.0.1:%PTC1_PG_PORT%) [evn\pgdata]
echo     - Tab 1: Backend FastAPI (Port 8001) - Chay ngay tai Tab nay
echo     - Tab 2: Web Client Vue 3 (Port 5174)
echo     - Tab 3: Flutter Mobile (Port 3000)

:: Mo Tab 2: Web Client
start "" wt -w 0 nt --title "Web Client (5174)" -d "%~dp0web" cmd /k "chcp 65001 >nul & call "%~dp0scripts\env\env.cmd" & cd /d "%~dp0web" & title [PTC1] Web Client (Port 5174) & echo [*] Dang chay Vite tai http://localhost:5174 ... & npm run dev"

:: Mo Tab 3: Mobile App
start "" wt -w 0 nt --title "Mobile App (3000)" -d "%~dp0mobile" cmd /k "chcp 65001 >nul & call "%~dp0scripts\env\env.cmd" & cd /d "%~dp0mobile" & title [PTC1] Mobile Client (Port 3000) & echo [*] Dang chay Flutter tai http://localhost:3000 ... & flutter run -d chrome --web-port=3000"

goto :START_BACKEND

:USE_LEGACY
echo [*] Khong tim thay Windows Terminal, khoi dong 3 cua so rieng biet...
start "PTC1 Web Client (Port 5174)" cmd /k "chcp 65001 >nul & call "%~dp0scripts\env\env.cmd" & cd /d "%~dp0web" & title [PTC1] Web Client (Port 5174) & echo [*] Dang chay Vite Dev Server tai http://localhost:5174 ... & npm run dev"
start "PTC1 Mobile App (Port 3000)" cmd /k "chcp 65001 >nul & call "%~dp0scripts\env\env.cmd" & cd /d "%~dp0mobile" & title [PTC1] Mobile Client (Port 3000) & echo [*] Dang khoi chay Flutter tren Google Chrome tai http://localhost:3000 ... & flutter run -d chrome --web-port=3000"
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
echo     - Chuyen sang Tab "Mobile App (3000)" de xem Flutter (Nhan 'r' de Hot Reload)
echo ==============================================================================
echo.

python -m uvicorn server.app.main:app --reload --host 0.0.0.0 --port 8001
pause
