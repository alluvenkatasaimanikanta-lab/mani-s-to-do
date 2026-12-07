param([string]$Exe)

$ErrorActionPreference = "Stop"
$dir = Join-Path $env:APPDATA "Momentum"
$db = Join-Path $dir "momentum.db"
$log = Join-Path $dir "app.log"

Write-Output ("STARTING=" + $Exe)
$p = Start-Process -FilePath $Exe -PassThru
Start-Sleep -Seconds 14

Write-Output ("PID=" + $p.Id)
Write-Output ("ALIVE=" + (-not $p.HasExited))
if ($p.HasExited) {
    Write-Output ("EXITCODE=" + $p.ExitCode)
}
Write-Output ("DATA_DIR=" + $dir)
Write-Output ("DB_EXISTS=" + (Test-Path $db))
if (Test-Path $db) {
    Write-Output ("DB_SIZE=" + (Get-Item $db).Length)
}
Get-ChildItem $dir -ErrorAction SilentlyContinue | ForEach-Object {
    Write-Output ("FILE=" + $_.Name)
}
if (Test-Path $log) {
    Write-Output "--- app.log tail ---"
    Get-Content $log -Tail 15 | ForEach-Object { Write-Output $_ }
}

if (-not $p.HasExited) {
    Stop-Process -Id $p.Id -Force
    Write-Output "STOPPED=1"
}
