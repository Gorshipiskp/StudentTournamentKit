# Self-check for docs/launch/run (non-interactive). Run from repo root or this folder.
$ErrorActionPreference = "Stop"
$here = $PSScriptRoot
$root = Resolve-Path (Join-Path $here "../../..")

$env:STK_LAUNCH_NONINTERACTIVE = "1"
. (Join-Path $here "_Stk-LaunchMenu.ps1")

if ((Get-StkMatchIdFromMenu -Purpose Fake) -ne "m_alpha") { throw "Fake default" }
if ((Get-StkMatchIdFromMenu -Purpose LiveCs2) -ne "m_live_cs2") { throw "Live default" }
if ((Invoke-StkMainLaunchMenu) -ne "Fake") { throw "Main NI" }

@(
    "scripts/dev-remote.ps1",
    "scripts/live-cs2-local.ps1",
    "scripts/dev-desk.ps1",
    "scripts/alpha-dry-run.ps1",
    "scripts/verify.ps1",
    "scripts/lib/Import-DotEnv.ps1"
) | ForEach-Object {
    $p = Join-Path $root $_
    if (-not (Test-Path $p)) { throw "missing $p" }
}

$errs = $null
Get-ChildItem (Join-Path $here "*.ps1") | Where-Object { $_.Name -notlike "_test*" } | ForEach-Object {
    $tokens = $null
    $e = $null
    $null = [System.Management.Automation.Language.Parser]::ParseFile($_.FullName, [ref]$tokens, [ref]$e)
    if ($e -and $e.Count -gt 0) {
        throw "parse $($_.Name): $($e[0].Message)"
    }
}

Write-Host "launch-kit-ok"
