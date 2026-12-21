@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -File "%~dp0Start-Studio.ps1" -Station
if errorlevel 1 pause
