param(
    [Parameter(Mandatory = $true)][string]$Target,
    [Parameter(Mandatory = $true)][string]$Icon,
    [string]$Name = "Momentum"
)

$ErrorActionPreference = "Stop"

$desktop = [Environment]::GetFolderPath("Desktop")
$linkPath = Join-Path $desktop ($Name + ".lnk")

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($linkPath)
$shortcut.TargetPath = $Target
$shortcut.WorkingDirectory = Split-Path -Parent $Target
$shortcut.IconLocation = $Icon
$shortcut.Description = "Momentum - Habit Tracker & Daily Planner"
$shortcut.WindowStyle = 1
$shortcut.Save()

Write-Output ("DESKTOP=" + $desktop)
Write-Output ("LINK=" + $linkPath)
Write-Output ("EXISTS=" + (Test-Path $linkPath))

$check = $shell.CreateShortcut($linkPath)
Write-Output ("POINTS_TO=" + $check.TargetPath)
Write-Output ("TARGET_EXISTS=" + (Test-Path $check.TargetPath))
Write-Output ("ICON=" + $check.IconLocation)
