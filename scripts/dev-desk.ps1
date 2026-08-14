# STK Dev Desk UI + API (TZ012)
# Usage (repo root):
#   .\scripts\dev-desk.ps1
# Opens UI http://127.0.0.1:5199 (needs Desk API on :7199)

$ErrorActionPreference = "Stop"

$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
$DeskDir = Join-Path $Root "apps\dev-desk"
$VenvPython = Join-Path $Root "apps\api\.venv\Scripts\python.exe"
$ApiScript = Join-Path $PSScriptRoot "dev-desk-api.ps1"

if (-not (Test-Path $DeskDir)) { throw "missing apps/dev-desk" }

# Start Desk API in a separate window if :7199 is free
$apiUp = $false
try {
  $r = Invoke-WebRequest -Uri "http://127.0.0.1:7199/health" -UseBasicParsing -TimeoutSec 1
  if ($r.StatusCode -ge 200) { $apiUp = $true }
} catch { $apiUp = $false }

if (-not $apiUp) {
  Write-Host "Starting Desk API on :7199 ..." -ForegroundColor Cyan
  Start-Process powershell -ArgumentList @("-NoExit", "-File", $ApiScript) | Out-Null
  Start-Sleep -Seconds 2
}

Push-Location $DeskDir
try {
  if (-not (Test-Path (Join-Path $DeskDir "node_modules"))) {
    Write-Host "npm install apps/dev-desk ..." -ForegroundColor Yellow
    npm install
    if ($LASTEXITCODE -ne 0) { throw "npm install failed" }
  }
  Write-Host "Dev Desk UI http://127.0.0.1:5199" -ForegroundColor Green
  npm run dev
}
finally {
  Pop-Location
}
