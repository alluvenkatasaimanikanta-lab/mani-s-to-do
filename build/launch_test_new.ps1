param(
    [Parameter(Mandatory = $true)][string]$Exe
)

$ErrorActionPreference = "Stop"

$sandbox = Join-Path $env:TEMP ("MomentumTest-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Path $sandbox | Out-Null

$env:APPDATA = $sandbox
$env:QT_QPA_PLATFORM = "offscreen"

$proc = Start-Process -FilePath $Exe -PassThru
Start-Sleep -Seconds 12

$alive = -not $proc.HasExited
Write-Output ("ALIVE=" + $alive)

$db = Join-Path $sandbox "Momentum\momentum.db"
if (Test-Path $db) {
    Write-Output ("DB=present size=" + (Get-Item $db).Length)
} else {
    Write-Output "DB=missing"
}

$log = Join-Path $sandbox "Momentum\app.log"
if (Test-Path $log) {
    Write-Output "--- app.log ---"
    Get-Content $log -Tail 4
}

if ($alive) { Stop-Process -Id $proc.Id -Force }
Start-Sleep -Seconds 1
Remove-Item -Recurse -Force $sandbox -ErrorAction SilentlyContinue
