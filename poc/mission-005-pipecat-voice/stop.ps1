$ErrorActionPreference = 'Stop'

$bot = Join-Path $PSScriptRoot 'bot.py'
$listenerProcessIds = @(
    Get-NetTCPConnection -LocalPort 7860 -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique
)
$targets = @(
    foreach ($processId in $listenerProcessIds) {
        $process = Get-CimInstance Win32_Process -Filter "ProcessId = $processId"
        if ($process.CommandLine -and $process.CommandLine.IndexOf($bot, [System.StringComparison]::OrdinalIgnoreCase) -ge 0) {
            $process
        }
    }
)

if ($targets.Count -eq 0) {
    if ($listenerProcessIds.Count -gt 0) {
        throw 'Port 7860 is in use, but no matching AINEX voice POC process was identified; no process was stopped.'
    }
    Write-Output 'AINEX voice POC is not running.'
    exit 0
}

foreach ($target in $targets) {
    Stop-Process -Id $target.ProcessId
}

Write-Output 'AINEX voice POC stopped. Logs were preserved in the logs directory.'
