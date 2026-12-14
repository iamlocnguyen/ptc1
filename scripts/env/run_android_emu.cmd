@echo off
rem ==============================================================================
rem PTC1 — Khoi dong may ao Android sieu nhe trong evn\ va chay Flutter Mobile (REQ-138, REQ-140)
rem Tham so tuy chon:
rem   --emu-only : Chi bat may ao, khong build va khong mo app
rem   <avd_name> : Ten AVD tuy chinh (mac dinh: ptc1_lite)
rem Mac dinh: moi lan chay luon build moi APK --profile (android-x64), cai de bang adb va mo app
rem (khong dung Hot Reload / flutter run -> luon co code moi nhat va tiet kiem ~1GB RAM)
rem Ma loi:
rem   1  : Thieu moi truong evn\, SDK, AVD hoac build/cai/mo APK that bai
rem   2  : May ao khoi dong qua thoi gian cho (120s)
rem ==============================================================================
setlocal EnableExtensions EnableDelayedExpansion

set "SCRIPT_DIR=%~dp0"
set "AVD_NAME=ptc1_lite"
rem 640 MB RAM cho Android 11 chay app-profile.apk (REQ-140)
set "EMU_RAM_MB=640"
set "EMU_ONLY=0"

:PARSE_ARGS
if "%~1"=="" goto :ARGS_DONE
if /I "%~1"=="--emu-only" (
    set "EMU_ONLY=1"
) else (
    set "AVD_NAME=%~1"
)
shift /1
goto :PARSE_ARGS
:ARGS_DONE

call "%SCRIPT_DIR%env.cmd"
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
    if "%%B"=="device" (
        echo %%A | findstr /B /C:"emulator-" >nul && if not defined EMU_SERIAL set "EMU_SERIAL=%%A"
    )
)

if defined EMU_SERIAL (
    echo [*] Phat hien may ao dang chay san: !EMU_SERIAL! ^(khong mo them may ao trung^).
    goto :WAIT_BOOT_COMPLETE
)

echo [*] Dang khoi dong may ao Android sieu nhe '%AVD_NAME%' ^(%EMU_RAM_MB% MB RAM, GPU host, 480x854^)...
del /q "%ANDROID_AVD_HOME%\%AVD_NAME%.avd\*.lock" >nul 2>&1
if not exist "%PTC1_EVN%\logs" mkdir "%PTC1_EVN%\logs" >nul 2>&1
rem Dung -gpu host -feature -Vulkan de tranh SwiftShader/llvmpipe ton RAM/CPU; -qemu -m de vuot san ep 2048MB cua Emulator 37.
rem Khoi chay qua launch_detached.py (--mode no-window) de emulator.exe khong bat them cua so terminal thu 2.
set "EMU_PY=%PTC1_EVN%\venv\Scripts\python.exe"
if not exist "!EMU_PY!" set "EMU_PY=%PTC1_EVN%\python\python.exe"
if not exist "!EMU_PY!" goto :LAUNCH_EMU_FALLBACK
if not exist "%SCRIPT_DIR%launch_detached.py" goto :LAUNCH_EMU_FALLBACK
"!EMU_PY!" "%SCRIPT_DIR%launch_detached.py" --mode no-window --log "%PTC1_EVN%\logs\emulator.log" -- "%EMU_EXE%" -avd "%AVD_NAME%" -accel on -gpu host -feature -Vulkan -cores 2 -no-boot-anim -no-audio -no-snapshot -no-metrics -crash-report-mode never -qemu -m %EMU_RAM_MB%
goto :WAIT_EMU_START

:LAUNCH_EMU_FALLBACK
start "PTC1 Android Lite (%AVD_NAME%)" "%EMU_EXE%" -avd "%AVD_NAME%" -accel on -gpu host -feature -Vulkan -cores 2 -no-boot-anim -no-audio -no-snapshot -no-metrics -crash-report-mode never -qemu -m %EMU_RAM_MB%

:WAIT_EMU_START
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

rem Tat 1 lan cac ung dung he thong thua tren Android de giai phong 80-150 MB RAM guest (REQ-140)
rem Giu nguyen providers.media, documentsui, externalstorage, packageinstaller, downloads, systemui, settings
set "DEBLOAT_MARKER=%ANDROID_AVD_HOME%\%AVD_NAME%.avd\.ptc1_debloated"
if not exist "%DEBLOAT_MARKER%" (
    "%ADB_EXE%" -s !EMU_SERIAL! shell pm list packages com.android.settings 2>nul | findstr /C:"package:com.android.settings" >nul && (
        echo [*] Dang tat cac ung dung he thong thua tren !EMU_SERIAL! ^(chi chay 1 lan^)...
        for %%P in (com.android.calendar com.android.contacts com.android.dialer com.android.messaging com.android.quicksearchbox com.android.printspooler com.android.wallpaper.livepicker) do (
            "%ADB_EXE%" -s !EMU_SERIAL! shell pm list packages %%P 2>nul | findstr /C:"package:%%P" >nul && (
                "%ADB_EXE%" -s !EMU_SERIAL! shell pm disable-user --user 0 %%P >nul 2>&1
            )
        )
        echo done>"%DEBLOAT_MARKER%"
    )
)

rem Dong bo toa do GPS that cua may chu Windows vao may ao (khong chan khoi dong neu loi)
if exist "%SCRIPT_DIR%sync_emu_location.ps1" (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_DIR%sync_emu_location.ps1" -Serial "!EMU_SERIAL!" -AdbExe "%ADB_EXE%"
)

if "%EMU_ONLY%"=="1" (
    exit /b 0
)

cd /d "%PTC1_ROOT%\mobile"
set "PROFILE_APK=%PTC1_ROOT%\mobile\build\app\outputs\flutter-apk\app-profile.apk"

rem Luon build moi APK --profile (incremental) moi lan chay de luon nhan code Mobile moi nhat ma khong can Hot Reload
echo [*] Dang build moi APK --profile ^(android-x64^) tu code Mobile hien tai...
call flutter build apk --profile --target-platform android-x64
if errorlevel 1 (
    echo [X] Build APK --profile that bai.
    exit /b 1
)
if not exist "%PROFILE_APK%" (
    echo [X] Khong tim thay file APK sau khi build: %PROFILE_APK%
    exit /b 1
)

echo [*] Dang cai dat app-profile.apk moi len !EMU_SERIAL!...
"%ADB_EXE%" -s !EMU_SERIAL! install -r "%PROFILE_APK%"
if errorlevel 1 (
    echo [X] Cai dat APK that bai.
    exit /b 1
)

echo [*] Dang mo app PTC1 Mobile tren !EMU_SERIAL! ^(ban --profile, khong giu flutter run^)...
"%ADB_EXE%" -s !EMU_SERIAL! shell am force-stop com.example.mobile >nul 2>&1
"%ADB_EXE%" -s !EMU_SERIAL! shell am start -n com.example.mobile/.MainActivity
if errorlevel 1 (
    echo [X] Khong the mo MainActivity tren !EMU_SERIAL!.
    exit /b 1
)
echo [V] Da build moi, cai dat va mo app thanh cong.
exit /b 0
