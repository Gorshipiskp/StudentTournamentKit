# Чеклист репетиции — спросит матч и, нужно ли обновить базу.

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "../../..")
$MenuPath = Join-Path $PSScriptRoot "_Stk-LaunchMenu.ps1"
. $MenuPath

$Script = Join-Path $Root "scripts/alpha-dry-run.ps1"
if (-not (Test-Path $Script)) {
    throw "Не найден scripts/alpha-dry-run.ps1"
}

$matchId = Get-StkMatchIdFromMenu -Purpose Fake

$doMigrate = $false
if (-not (Test-StkLaunchNonInteractive)) {
    Write-Host ""
    Write-Host "Обновить базу данных перед проверкой?"
    Write-Host "  1) Нет (обычно достаточно)"
    Write-Host "  2) Да — если недавно скачивали новую версию проекта (git pull)"
    Write-Host ""
    $m = Read-StkLaunchChoice "Enter = 1" "1"
    if ($m -eq "2") { $doMigrate = $true }
}

Set-Location $Root
if ($doMigrate) {
    & $Script -Migrate -MatchId $matchId
}
else {
    & $Script -MatchId $matchId
}
