@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -NonInteractive -Command "if (Get-Process cs2 -ErrorAction SilentlyContinue) { Write-Host 'CS2 already running. Stop it before running this test.'; exit 1 }"
if errorlevel 1 goto failed
python -I -X utf8 -u "%~dp0stk-bots.py"
if errorlevel 1 goto failed
pause
exit /b 0
:failed
pause
exit /b 1
