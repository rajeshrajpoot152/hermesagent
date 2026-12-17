param(
  [string]$Time = "09:00",
  [switch]$AutoPublish
)

$ErrorActionPreference = "Stop"
$Root = "D:\hermesagent\projects\community-agent-hub"
$Py = "D:\hermesagent\data\tools\python-3.14.9+20261021-win32-x64\python.exe"
$TaskName = "HermesCommunityHubDaily"

$ArgsList = "-m hub.daily_digest --root `"$Root`" --hermes-home `"D:\hermesagent\data`""
if ($AutoPublish) {
  $ArgsList += " --auto-publish"
}

$Action = New-ScheduledTaskAction -Execute $Py -Argument $ArgsList -WorkingDirectory $Root
$Trigger = New-ScheduledTaskTrigger -Daily -At $Time
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Force | Out-Null
Write-Host "Registered '$TaskName' to run daily at $Time (WorkingDirectory: $Root)."
