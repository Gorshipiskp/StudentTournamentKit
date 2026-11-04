# STK launch kit — full verify GATE (pytest, builds, fake-cs2, go test)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "../../..")
$Script = Join-Path $Root "scripts/verify.ps1"
if (-not (Test-Path $Script)) {
    throw "Missing $Script"
}
Set-Location $Root
& $Script
