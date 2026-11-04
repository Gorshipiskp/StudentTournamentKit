# Проверка: отвечает ли платформа

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "../../..")
$Lib = Join-Path $Root "scripts/lib/Import-DotEnv.ps1"
if (Test-Path $Lib) {
    . $Lib
    $EnvFile = Join-Path $Root ".env"
    if (Test-Path $EnvFile) {
        Import-StkDotEnv -Path $EnvFile
    }
}
$port = if ($env:API_PORT) { $env:API_PORT } else { "8000" }
$base = "http://127.0.0.1:$port"

Write-Host ""
Write-Host "Проверяем платформу на $base ..." -ForegroundColor Cyan
Write-Host ""

try {
    $null = Invoke-RestMethod -Uri "$base/health" -Method Get -TimeoutSec 5
    Write-Host "Сервис отвечает." -ForegroundColor Green
}
catch {
    Write-Host "Не удалось подключиться к API." -ForegroundColor Red
    Write-Host "Сначала запустите 00-zapusk.ps1 (пункт 1, репетиция) и дождитесь окон." -ForegroundColor Yellow
    exit 1
}

Write-Host ""
Write-Host "Проверяем базу данных ..." -ForegroundColor DarkGray
try {
    $r = Invoke-WebRequest -Uri "$base/ready" -UseBasicParsing -TimeoutSec 10
    if ($r.StatusCode -ge 200 -and $r.StatusCode -lt 300) {
        Write-Host "База доступна." -ForegroundColor Green
    }
    else {
        Write-Host "База не отвечает (код $($r.StatusCode))." -ForegroundColor Red
        exit 1
    }
}
catch {
    Write-Host "База недоступна или API ещё поднимается." -ForegroundColor Red
    Write-Host "Проверьте настройки MySQL в файле .env в корне проекта." -ForegroundColor Yellow
    exit 1
}

Write-Host ""
Write-Host "Всё в порядке." -ForegroundColor Green
