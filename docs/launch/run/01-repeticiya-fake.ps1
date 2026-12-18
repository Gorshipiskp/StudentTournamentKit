# Репетиция без игры — скрипт сам спросит про матч.

$ErrorActionPreference = "Stop"

$Root = Resolve-Path (Join-Path $PSScriptRoot "../../..")
$MenuPath = Join-Path $PSScriptRoot "_Stk-LaunchMenu.ps1"
. $MenuPath

$Script = Join-Path $Root "scripts/dev-remote.ps1"
if (-not (Test-Path $Script)) {
    throw "Не найден scripts/dev-remote.ps1 — проверьте, что репозиторий целый."
}

$matchId = Get-StkMatchIdFromMenu -Purpose Fake
Confirm-StkLaunchProceed -MatchId $matchId -What "репетиция (панели, overlay, учебный режиссёр)"

Set-Location $Root
$pwsh = Get-Command pwsh -ErrorAction SilentlyContinue
if (-not $pwsh) {
    throw "Для запуска STK требуется PowerShell 7 (pwsh). Установите PowerShell 7 и повторите запуск."
}
& $pwsh.Source -NoProfile -ExecutionPolicy Bypass -File $Script -MatchId $matchId
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
