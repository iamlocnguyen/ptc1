@echo off
rem ==============================================================================
rem PTC1 — Khoi dong may ao Android sieu nhe trong evn\ va chay Flutter Mobile (REQ-138, REQ-140)
rem Tham so tuy chon:
rem   --emu-only : Chi bat may ao, khong mo app
rem   --rebuild  : Build lai APK --profile (khi vua sua code Mobile) roi cai & mo app
rem   --dev      : Chay bang 'flutter run' (giu Hot Reload 'r', ton them ~1GB RAM Windows)
rem   <avd_name> : Ten AVD tuy chinh (mac dinh: ptc1_lite)
rem Mac dinh: cai & mo thang APK --profile bang adb (khong treo flutter run -> tiet kiem ~1GB RAM, app muot hon)
rem Ma loi:
rem   1  : Thieu moi truong evn\, SDK hoac AVD
rem   2  : May ao khoi dong qua thoi gian cho (120s)
rem ==============================================================================
setlocal EnableExtensions EnableDelayedExpansion

set "SCRIPT_DIR=%~dp0"
set "AVD_NAME=ptc1_lite"
rem 640 MB RAM cho Android 11 voi app-profile.apk (tu dong nang len 768 MB khi chay --dev Hot Reload - REQ-140)
set "EMU_RAM_MB=640"
set "EMU_ONLY=0"
set "RUN_DEV=0"
set "FORCE_REBUILD=0"

:PARSE_ARGS
if "%~1"=="" goto :ARGS_DONE
if /I "%~1"=="--emu-only" (
    set "EMU_ONLY=1"
) else if /I "%~1"=="--dev" (
    set "RUN_DEV=1"
    set "EMU_RAM_MB=768"
) else if /I "%~1"=="--rebuild" (
    set "FORCE_REBUILD=1"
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
) else (
    echo [*] Dang khoi dong may ao Android sieu nhe '%AVD_NAME%' ^(%EMU_RAM_MB% MB RAM, GPU host, 480x854^)...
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
if "%RUN_DEV%"=="1" (
    echo [*] Dang chay Flutter Mobile che do DEV ^(Hot Reload 'r'^) tren !EMU_SERIAL!...
    call flutter run -d !EMU_SERIAL! --no-enable-impeller
    exit /b !ERRORLEVEL!
)

set "PROFILE_APK=%PTC1_ROOT%\mobile\build\app\outputs\flutter-apk\app-profile.apk"
set "NEED_BUILD=0"
if "%FORCE_REBUILD%"=="1" set "NEED_BUILD=1"
if not exist "%PROFILE_APK%" set "NEED_BUILD=1"

if "%NEED_BUILD%"=="1" (
    echo [*] Dang build APK --profile ^(android-x64^) de chay muot va khong treo Hot Reload...
    call flutter build apk --profile --target-platform android-x64
    if errorlevel 1 (
        echo [X] Build APK --profile that bai.
        exit /b 1
    )
)

rem Chi cai lai APK khi vua build moi hoac app chua co tren may ao
set "NEED_INSTALL=%NEED_BUILD%"
if "%NEED_INSTALL%"=="0" (
    "%ADB_EXE%" -s !EMU_SERIAL! shell pm list packages com.example.mobile 2>nul | findstr /C:"package:com.example.mobile" >nul || set "NEED_INSTALL=1"
)

if "%NEED_INSTALL%"=="1" (
    echo [*] Dang cai dat app-profile.apk len !EMU_SERIAL!...
    "%ADB_EXE%" -s !EMU_SERIAL! install -r "%PROFILE_APK%"
    if errorlevel 1 (
        echo [X] Cai dat APK that bai.
        exit /b 1
    )
)

echo [*] Dang mo app PTC1 Mobile tren !EMU_SERIAL! ^(khong giu flutter run - tiet kiem ~1GB RAM^)...
"%ADB_EXE%" -s !EMU_SERIAL! shell am force-stop com.example.mobile >nul 2>&1
"%ADB_EXE%" -s !EMU_SERIAL! shell am start -n com.example.mobile/.MainActivity
if errorlevel 1 (
    echo [X] Khong the mo MainActivity tren !EMU_SERIAL!.
    exit /b 1
)
echo [V] App da mo thanh cong. ^(Sua code Mobile: chay 'scripts\env\run_android_emu.cmd --rebuild', can Hot Reload: '--dev'^)
exit /b 0
