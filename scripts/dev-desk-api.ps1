# ASCII-only: STK Dev Desk API (TZ012) - 127.0.0.1:7199
# Usage (repo root): .\scripts\dev-desk-api.ps1

$ErrorActionPreference = "Stop"

$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
$DeskDir = Join-Path $Root "apps\dev-desk"
$VenvPython = Join-Path $Root "apps\api\.venv\Scripts\python.exe"

if (-not (Test-Path $DeskDir)) {
  throw "missing apps/dev-desk"
}

if (Test-Path $VenvPython) {
  $python = $VenvPython
}
else {
  $pyCmd = Get-Command python -ErrorAction SilentlyContinue
  if (-not $pyCmd) { throw "Python not found. Create apps/api/.venv first." }
  $python = $pyCmd.Source
}

Write-Host "Dev Desk API http://127.0.0.1:7199" -ForegroundColor Cyan
Write-Host "  GET /health" -ForegroundColor DarkGray
Write-Host "  GET /api/processes" -ForegroundColor DarkGray

Set-Location $DeskDir
& $python -m uvicorn server.main:app --host 127.0.0.1 --port 7199
if ($LASTEXITCODE -ne 0) {
  throw "uvicorn failed"
}
