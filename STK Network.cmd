@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -File "%~dp0Start-Studio.ps1" -Network -Port 8790
if errorlevel 1 pause
