@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title OnDeck v1.7 - NEXT Section
set "EVT_FILE=C:\DCT Meets\Current\lynx.evt"
REM You may replace EVT_FILE with the absolute path to the live file.
REM Example: set "EVT_FILE=C:\Lynx\lynx.evt"
if not exist "%EVT_FILE%" (
  echo [ERROR] Live EVT not found: "%EVT_FILE%"
  echo Edit EVT_FILE in this batch file to the correct location.
  goto :finish
)
echo =======================================================
echo  OnDeck 1.7 - NEXT Section Launcher
echo  EVT: %EVT_FILE%
echo  Web: http://localhost:8088/api/diagnostics
echo  LSS: TCP port 5213
echo =======================================================
echo.
REM Avoid starting the browser or placement window until Python is confirmed working.
where py >nul 2>&1
if not errorlevel 1 (
  py -3 -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1
  if not errorlevel 1 (
    set "PYEXE=py -3"
    goto :python_found
  )
)
where python >nul 2>&1
if not errorlevel 1 (
  python -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1
  if not errorlevel 1 (
    set "PYEXE=python"
    goto :python_found
  )
)
echo [ERROR] Python 3.10 or newer could not be found.
echo Install Python or use the interpreter from your working OnDeck v1.5 setup.
goto :finish
:python_found
echo Using: %PYEXE%
echo Opening display only after web server is ready...
start "OnDeck Display Launcher" /min powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Auto_Open_Display.ps1"
echo.
echo Starting OnDeck. If it exits, copy the error shown below.
echo.
%PYEXE% -u "%~dp0ondeck.py" --evt "%EVT_FILE%" --web-port 8088 --lss-protocol tcp --lss-port 5213
set "EXIT_CODE=%ERRORLEVEL%"
echo.
echo [STOPPED] OnDeck exited with code %EXIT_CODE%.
echo If the error contains 'Address already in use', close any older OnDeck instance.
:finish
echo.
echo This window is intentionally kept open for troubleshooting.
pause
endlocal
