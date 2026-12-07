$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

$running = Get-Process Momentum -ErrorAction SilentlyContinue
if ($running) {
    Write-Output ("Close Momentum first. Still running: " + ($running.Id -join ", "))
    exit 1
}

$new = Join-Path $root "dist_new\Momentum"
$old = Join-Path $root "dist\Momentum"
if (-not (Test-Path $new)) {
    Write-Output "Nothing to move: dist_new\Momentum is missing."
    exit 1
}

if (Test-Path $old) { Remove-Item -Recurse -Force $old }
Move-Item $new $old
Remove-Item -Recurse -Force (Join-Path $root "dist_new") -ErrorAction SilentlyContinue

$exe = Join-Path $old "Momentum.exe"
$shell = New-Object -ComObject WScript.Shell
$linkPath = Join-Path ([Environment]::GetFolderPath("Desktop")) "Momentum.lnk"
$shortcut = $shell.CreateShortcut($linkPath)
$shortcut.TargetPath = $exe
$shortcut.WorkingDirectory = $old
$shortcut.IconLocation = (Join-Path $root "assets\icon.ico") + ",0"
$shortcut.Description = "Momentum - Habit Tracker & Daily Planner"
$shortcut.Save()

Write-Output ("DONE=" + (Test-Path $exe))
Write-Output ("SHORTCUT=" + $linkPath)
