param(
    [ValidateRange(1024,65535)][int]$Port = 8787,
    [switch]$NoBrowser,
    [switch]$Agent,
    [switch]$Station,
    [switch]$Network,
    [switch]$Highlights,
    [string]$Address
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    $python = Join-Path $PSScriptRoot 'apps/studio/.venv/Scripts/python.exe'
    $requirements = Join-Path $PSScriptRoot 'apps/studio/requirements.txt'
    $marker = Join-Path $PSScriptRoot 'apps/studio/.venv/installed.sha256'
    $hash = (Get-FileHash -LiteralPath $requirements -Algorithm SHA256).Hash
    if (-not (Test-Path -LiteralPath $python)) {
        if (Get-Command py -ErrorAction SilentlyContinue) {
            py -3 -m venv apps/studio/.venv
        } else {
            python -m venv apps/studio/.venv
        }
        if ($LASTEXITCODE) { throw 'Python 3.11+ is required.' }
    }
    if (-not (Test-Path -LiteralPath $marker) -or (Get-Content -LiteralPath $marker) -ne $hash) {
        & $python -m pip install --disable-pip-version-check -r $requirements
        if ($LASTEXITCODE) { throw 'Could not install Studio dependencies.' }
        Set-Content -LiteralPath $marker -Value $hash
    }
    if ($Highlights) {
        & $python -m pip install --disable-pip-version-check -r apps/studio/requirements-highlights.txt
        if ($LASTEXITCODE) { throw 'Could not install demo tools.' }
        & $python -X utf8 -m apps.studio.highlights
    } elseif ($Station) {
        & $python -X utf8 -u -m apps.studio.station
    } elseif ($Agent) {
        & $python -m apps.studio.agent
    } else {
        $launchArgs = @('--port', $Port)
        if ($NoBrowser) { $launchArgs += '--no-browser' }
        if ($Network) { $launchArgs += '--network' }
        if ($Address) { $launchArgs += @('--host', $Address) }
        & $python -X utf8 -m apps.studio.launch @launchArgs
    }
    if ($LASTEXITCODE) { throw "Studio exited with code $LASTEXITCODE" }
} finally {
    Pop-Location
}
