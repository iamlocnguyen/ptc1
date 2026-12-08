@echo off
rem ==============================================================================
rem PTC1 — Khoi dong may ao Android sieu nhe trong evn\ va chay Flutter Mobile (REQ-138)
rem Tham so tuy chon:
rem   %1 : Ten AVD (mac dinh: ptc1_lite) hoac --emu-only (chi bat may ao)
rem   %2 : --emu-only (khi %1 la ten AVD)
rem Ma loi:
rem   1  : Thieu moi truong evn\, SDK hoac AVD
rem   2  : May ao khoi dong qua thoi gian cho (120s)
rem ==============================================================================
setlocal EnableExtensions EnableDelayedExpansion

set "AVD_NAME=ptc1_lite"
set "EMU_RAM_MB=768"
set "EMU_ONLY=0"

if /I "%~1"=="--emu-only" (
    set "EMU_ONLY=1"
) else if not "%~1"=="" (
    set "AVD_NAME=%~1"
    if /I "%~2"=="--emu-only" set "EMU_ONLY=1"
)

call "%~dp0env.cmd"
if errorlevel 1 (
    echo [X] Khong the nap moi truong evn\.
    exit /b 1
)

set "EMU_EXE=%ANDROID_HOME%\emulator\emulator.exe"
set "ADB_EXE=%ANDROID_HOME%\platform-tools\adb.exe"

if not exist "%EMU_EXE%" (
    echo [X] Chua cai Android Emulator trong evn\android-sdk.
    echo     Chay lenh sau de cai tu dong:
    echo     powershell -NoProfile -ExecutionPolicy Bypass -File "%PTC1_ROOT%\scripts\env\setup_android_emu.ps1"
    exit /b 1
)
if not exist "%ADB_EXE%" (
    echo [X] Thieu adb.exe tai %ADB_EXE%.
    exit /b 1
)
if not exist "%ANDROID_AVD_HOME%\%AVD_NAME%.ini" (
    echo [X] Khong tim thay AVD '%AVD_NAME%' tai %ANDROID_AVD_HOME%.
    echo     Chay setup_android_emu.ps1 de tao AVD.
    exit /b 1
)

rem Kiem tra xem da co may ao Android nao dang chay hoac dang boot chua (tranh mo trung 2 may ao ton RAM - S7)
"%ADB_EXE%" start-server >nul 2>&1
set "EMU_SERIAL="
for /f "tokens=1,2" %%A in ('"%ADB_EXE%" devices 2^>nul') do (
    echo %%A | findstr /B /C:"emulator-" >nul && if not defined EMU_SERIAL set "EMU_SERIAL=%%A"
)

if defined EMU_SERIAL (
    echo [*] Phat hien may ao dang chay san: !EMU_SERIAL! ^(khong mo them may ao trung^).
) else (
    echo [*] Dang khoi dong may ao Android sieu nhe '%AVD_NAME%' ^(%EMU_RAM_MB% MB RAM, GPU host, 540x960^)...
    del /q "%ANDROID_AVD_HOME%\%AVD_NAME%.avd\*.lock" >nul 2>&1
    rem Dung -gpu host -feature -Vulkan de tranh SwiftShader/llvmpipe ton RAM/CPU; -qemu -m de vuot san ep 2048MB cua Emulator 37
    start "PTC1 Android Lite (%AVD_NAME%)" "%EMU_EXE%" -avd "%AVD_NAME%" -accel on -gpu host -feature -Vulkan -cores 2 -no-boot-anim -no-audio -no-snapshot -no-metrics -crash-report-mode never -qemu -m %EMU_RAM_MB%

    rem Doi emulator xuat hien trang thai 'device' trong adb devices (toi da 120 giay)
    set /a WAIT_SEC=0
    :WAIT_EMU_ATTACH
    for /f "tokens=1,2" %%A in ('"%ADB_EXE%" devices 2^>nul') do (
        if "%%B"=="device" (
            echo %%A | findstr /B /C:"emulator-" >nul && if not defined EMU_SERIAL set "EMU_SERIAL=%%A"
        )
    )
    if defined EMU_SERIAL goto :WAIT_BOOT_COMPLETE
    if !WAIT_SEC! GEQ 120 (
        echo [X] Qua thoi gian cho ^(120s^) ma may ao chua ket noi ADB.
        exit /b 2
    )
    ping -n 3 127.0.0.1 >nul
    set /a WAIT_SEC+=2
    goto :WAIT_EMU_ATTACH
)

:WAIT_BOOT_COMPLETE
echo [*] Dang cho Android hoan tat khoi dong tren !EMU_SERIAL!...
set /a BOOT_SEC=0
:POLL_BOOT
set "BOOT_DONE="
for /f "delims=" %%R in ('"%ADB_EXE%" -s !EMU_SERIAL! shell getprop sys.boot_completed 2^>nul') do set "BOOT_DONE=%%R"
set "BOOT_DONE=!BOOT_DONE: =!"
if "!BOOT_DONE!"=="1" goto :BOOT_READY
if !BOOT_SEC! GEQ 120 (
    echo [X] Qua thoi gian cho ^(120s^) ma Android chua boot xong.
    exit /b 2
)
ping -n 3 127.0.0.1 >nul
set /a BOOT_SEC+=2
goto :POLL_BOOT

:BOOT_READY
echo [V] May ao !EMU_SERIAL! da san sang!

if "%EMU_ONLY%"=="1" (
    exit /b 0
)

cd /d "%PTC1_ROOT%\mobile"
echo [*] Dang chay Flutter Mobile tren may ao !EMU_SERIAL! ^(Nhan 'r' de Hot Reload, 'q' de thoat^)...
call flutter run -d !EMU_SERIAL! --no-enable-impeller
exit /b %ERRORLEVEL%
