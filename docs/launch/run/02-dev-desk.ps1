# STK launch kit — Dev Desk UI + orchestrator

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "../../..")
$Script = Join-Path $Root "scripts/dev-desk.ps1"
if (-not (Test-Path $Script)) {
    throw "Missing $Script"
}
Set-Location $Root
& $Script
