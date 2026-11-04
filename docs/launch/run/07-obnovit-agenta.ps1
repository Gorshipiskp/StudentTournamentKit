# Swap the director program. OBS stays open.
# Asks nothing: the receiver calls this with -Unattended.
param([switch]$Unattended)

$ErrorActionPreference = "Stop"
if (-not $Unattended) {
    Write-Host "This step is run by the live receiver."
    exit 1
}

$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..\..")
$AgentDir = Join-Path $Root "apps\director-agent"
$Next = Join-Path $AgentDir "stk-director-agent.next.exe"
$Live = Join-Path $AgentDir "stk-director-agent.exe"
if (-not (Test-Path $Next)) { Write-Host "next agent file is missing"; exit 1 }

if (-not $env:STK_MATCH_ID -or -not $env:STK_AGENT_TOKEN) {
    Write-Host "match id or agent token is missing; live agent was not stopped"
    exit 75
}

& $Next --version
if ($LASTEXITCODE -ne 0) { Write-Host "new agent did not start"; exit 1 }

$Prev = Join-Path $AgentDir "stk-director-agent.prev.exe"
if (Test-Path $Live) {
    try {
        Copy-Item -Force -Path $Live -Destination $Prev
    } catch {
        Write-Host "could not keep a copy of the live agent"
        exit 75
    }
}

$SecretPath = Join-Path $Root "logs\director-agent.control"
$Port = if ($env:STK_AGENT_CONTROL_PORT) { $env:STK_AGENT_CONTROL_PORT } else { "27110" }
$healthUrl = "http://127.0.0.1:$Port/v1/health"
$wasRunning = $false
if (Test-Path $SecretPath) {
    $Secret = (Get-Content -Raw -Path $SecretPath).Trim()
    $up = $false
    try {
        Invoke-WebRequest -Method GET -Uri $healthUrl -Headers @{ "X-STK-Control" = $Secret } -UseBasicParsing | Out-Null
        $up = $true
    } catch {
        $up = $false
    }
    if ($up) {
        $wasRunning = $true
        try {
            Invoke-WebRequest -Method POST -Uri "http://127.0.0.1:$Port/v1/shutdown" -Headers @{ "X-STK-Control" = $Secret } -UseBasicParsing | Out-Null
        } catch {
            Write-Host "agent did not accept shutdown"
            exit 75
        }
    }
}
$still = @(Get-Process -Name "stk-director-agent" -ErrorAction SilentlyContinue)
if ($still -and -not $wasRunning) {
    Write-Host "agent is running but cannot be asked to stop"
    exit 75
}
if ($wasRunning) {
    $gone = $false
    for ($i = 0; $i -lt 16; $i++) {
        Start-Sleep -Milliseconds 500
        if (-not (Get-Process -Name "stk-director-agent" -ErrorAction SilentlyContinue)) { $gone = $true; break }
    }
    if (-not $gone) { Write-Host "old agent is still running"; exit 75 }
}

function Start-LiveAgent([string]$Exe) {
    $agentArgs = @("--platform", $(if ($env:STK_PLATFORM_URL) { $env:STK_PLATFORM_URL } else { "http://127.0.0.1:8000" }), "--match", $env:STK_MATCH_ID, "--token", $env:STK_AGENT_TOKEN)
    if ($env:STK_OBS_URL) { $agentArgs += @("--obs-url", $env:STK_OBS_URL) }
    if ($env:STK_OBS_PASSWORD) { $agentArgs += @("--obs-password", $env:STK_OBS_PASSWORD) }
    Start-Process -FilePath $Exe -ArgumentList $agentArgs -WorkingDirectory $AgentDir | Out-Null
}

$moved = $false
for ($i = 0; $i -lt 10; $i++) {
    try {
        Move-Item -Force -Path $Next -Destination $Live
        $moved = $true
        break
    } catch {
        Start-Sleep -Milliseconds 300
    }
}
if (-not $moved) {
    if ($wasRunning -and (Test-Path $Live)) { Start-LiveAgent $Live }
    Write-Host "could not replace the agent file"
    exit 75
}
Start-LiveAgent $Live
$came = $false
for ($i = 0; $i -lt 40; $i++) {
    Start-Sleep -Milliseconds 500
    if (-not (Test-Path $SecretPath)) { continue }
    $sec = (Get-Content -Raw -Path $SecretPath).Trim()
    try {
        Invoke-WebRequest -Method GET -Uri $healthUrl -Headers @{ "X-STK-Control" = $sec } -UseBasicParsing | Out-Null
        $came = $true
        break
    } catch {
        $came = $false
    }
}
if ($came) { exit 0 }
Get-Process -Name "stk-director-agent" -ErrorAction SilentlyContinue | Stop-Process -Force
for ($i = 0; $i -lt 10; $i++) {
    if (-not (Get-Process -Name "stk-director-agent" -ErrorAction SilentlyContinue)) { break }
    Start-Sleep -Milliseconds 300
}
if (Test-Path $Prev) {
    Move-Item -Force -Path $Prev -Destination $Live
    Start-LiveAgent $Live
}
Write-Host "new agent did not answer; previous agent was started again"
exit 1
