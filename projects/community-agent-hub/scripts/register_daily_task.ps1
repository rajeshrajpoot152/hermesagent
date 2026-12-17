param(
  [string]$Time = "09:00",
  [switch]$AutoPublish
)

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
$RepoRoot = Split-Path (Split-Path $Root -Parent) -Parent
$HermesHome = if ($env:HERMES_HOME) { $env:HERMES_HOME } else { Join-Path $RepoRoot "data" }
$BundledPy = Get-ChildItem -Path (Join-Path $HermesHome "tools") -Filter "python.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName
$Py = if ($BundledPy) { $BundledPy } else { (Get-Command python -ErrorAction Stop).Source }
$TaskName = "HermesCommunityHubDaily"

$ArgsList = "-m hub.daily_digest --root `"$Root`" --hermes-home `"$HermesHome`""
if ($AutoPublish) {
  $ArgsList += " --auto-publish"
}

$Action = New-ScheduledTaskAction -Execute $Py -Argument $ArgsList -WorkingDirectory $Root
$Trigger = New-ScheduledTaskTrigger -Daily -At $Time
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Force | Out-Null
Write-Host "Registered '$TaskName' to run daily at $Time (WorkingDirectory: $Root)."
