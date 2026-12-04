$ErrorActionPreference = 'Stop'

$root = $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    $python = 'D:\AINEX_NEXUS\poc\mission-002-nemotron-voice\.venv\Scripts\python.exe'
}
$bot = Join-Path $root 'bot.py'
$logDirectory = Join-Path $root 'logs'
$runId = [Guid]::NewGuid().ToString('N')
$stdoutLog = Join-Path $logDirectory "server.$runId.stdout.log"
$stderrLog = Join-Path $logDirectory "server.$runId.stderr.log"
$url = 'http://127.0.0.1:7860/health'

$existingListener = Get-NetTCPConnection -LocalPort 7860 -State Listen -ErrorAction SilentlyContinue
if ($existingListener) {
    $listenerProcessIds = @($existingListener | Select-Object -ExpandProperty OwningProcess -Unique)
    $matchingProcesses = @(
        foreach ($processId in $listenerProcessIds) {
            $process = Get-CimInstance Win32_Process -Filter "ProcessId = $processId"
            if ($process.CommandLine -and $process.CommandLine.IndexOf($bot, [System.StringComparison]::OrdinalIgnoreCase) -ge 0) {
                $process
            }
        }
    )
    if ($matchingProcesses.Count -ne $listenerProcessIds.Count) {
        throw 'Port 7860 is already in use by another process; no process was changed.'
    }

    try {
        $existingHealth = Invoke-RestMethod -Uri $url -TimeoutSec 3
        if ($existingHealth.status -eq 'ok') {
            Write-Output 'AINEX voice POC is already running at http://127.0.0.1:7860/'
            exit 0
        }
    } catch {
        throw 'The AINEX voice POC is listening, but /health could not be verified; no process was changed.'
    }
    throw 'The AINEX voice POC is listening, but /health did not return status ok; no process was changed.'
}

if (-not $env:NVIDIA_API_KEY) {
    $machineKey = [Environment]::GetEnvironmentVariable('NVIDIA_API_KEY', 'Machine')
    if ($machineKey) {
        $env:NVIDIA_API_KEY = $machineKey
    }
}
if (-not $env:NVIDIA_API_KEY) {
    throw 'NVIDIA_API_KEY is not available in Process or Machine scope. Its value is not displayed.'
}
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw "Pipecat virtual environment not found: $python"
}

New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
$server = Start-Process `
    -FilePath $python `
    -ArgumentList @(
        $bot,
        '--host', '127.0.0.1',
        '--port', '7860',
        '--transport', 'webrtc',
        '--allowed-origins', 'http://127.0.0.1:7860', 'http://localhost:7860'
    ) `
    -WorkingDirectory $root `
    -RedirectStandardOutput $stdoutLog `
    -RedirectStandardError $stderrLog `
    -PassThru `
    -WindowStyle Hidden

$lastError = 'health endpoint did not become ready'
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    Start-Sleep -Seconds 2
    $server.Refresh()
    if ($server.HasExited) {
        throw "Pipecat exited during startup. Review logs in $logDirectory (no credentials are written by this script)."
    }
    try {
        $health = Invoke-RestMethod -Uri $url -TimeoutSec 2
        if ($health.status -eq 'ok') {
            Write-Output "AINEX voice POC ready at http://127.0.0.1:7860/ (PID $($server.Id))"
            Write-Output "Logs: $logDirectory"
            exit 0
        }
    } catch {
        $lastError = $_.Exception.Message
    }
}

Stop-Process -Id $server.Id -ErrorAction SilentlyContinue
throw "Pipecat did not become ready: $lastError. Review logs in $logDirectory."
