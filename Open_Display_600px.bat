@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Open_Display_600px.ps1"
if errorlevel 1 pause
