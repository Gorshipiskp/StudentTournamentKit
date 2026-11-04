# Живая игра CS2 на этом ПК — скрипт сам спросит про матч.

$ErrorActionPreference = "Stop"

$Root = Resolve-Path (Join-Path $PSScriptRoot "../../..")
$MenuPath = Join-Path $PSScriptRoot "_Stk-LaunchMenu.ps1"
. $MenuPath

$Script = Join-Path $Root "scripts/live-cs2-local.ps1"
if (-not (Test-Path $Script)) {
    throw "Не найден scripts/live-cs2-local.ps1"
}

$matchId = Get-StkMatchIdFromMenu -Purpose LiveCs2
Confirm-StkLaunchProceed -MatchId $matchId -What "живой CS2 + панели"

Set-Location $Root
& $Script -MatchId $matchId
