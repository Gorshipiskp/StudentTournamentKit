# Главный запуск STK — без параметров. Скрипт сам задаст вопросы.
#   cd C:\BestCSTournaments
#   .\docs\launch\run\00-zapusk.ps1

$ErrorActionPreference = "Stop"

$Root = Resolve-Path (Join-Path $PSScriptRoot "../../..")
$MenuPath = Join-Path $PSScriptRoot "_Stk-LaunchMenu.ps1"
if (-not (Test-Path $MenuPath)) {
    throw "Не найден файл меню: $MenuPath"
}

try {
    . $MenuPath
}
catch {
    Write-Host "Не удалось загрузить меню." -ForegroundColor Yellow
    Write-Host "Попробуйте PowerShell 7 (команда pwsh) или выполните:" -ForegroundColor Yellow
    Write-Host "  .\docs\launch\run\_write-utf8bom.ps1" -ForegroundColor Yellow
    throw
}

Set-Location $Root

$action = Invoke-StkMainLaunchMenu

function Invoke-LaunchChild {
    param([string]$ChildScript)
    & $ChildScript
    if ($null -ne $LASTEXITCODE -and $LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}

switch ($action) {
    "Exit" {
        Write-Host "Выход."
        exit 0
    }
    "Fake" {
        Invoke-LaunchChild (Join-Path $PSScriptRoot "01-repeticiya-fake.ps1")
        exit 0
    }
    "LiveCs2" {
        Invoke-LaunchChild (Join-Path $PSScriptRoot "03-live-cs2-local.ps1")
        exit 0
    }
    "DevDesk" {
        Invoke-LaunchChild (Join-Path $PSScriptRoot "02-dev-desk.ps1")
        exit 0
    }
    "Health" {
        Invoke-LaunchChild (Join-Path $PSScriptRoot "04-proverka-health.ps1")
        exit 0
    }
    "Verify" {
        Invoke-LaunchChild (Join-Path $PSScriptRoot "06-verify-gate.ps1")
        exit 0
    }
    default {
        Invoke-LaunchChild (Join-Path $PSScriptRoot "01-repeticiya-fake.ps1")
        exit 0
    }
}
