# Live receiver on the director laptop. Idle when the read token is empty.
$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..\..")
$env:PYTHONPATH = Join-Path $Root "tools"
$env:STK_ROOT = $Root
Set-Location $Root
python -m live_receive run --role laptop
