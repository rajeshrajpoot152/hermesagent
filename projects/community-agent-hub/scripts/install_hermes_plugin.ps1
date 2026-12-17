param(
  [string]$HermesHome = "D:\hermesagent\data"
)

$ErrorActionPreference = "Stop"
$Src = Resolve-Path (Join-Path $PSScriptRoot "..\hermes-integration")

Copy-Item (Join-Path $Src "plugins\community-hub") (Join-Path $HermesHome "plugins\") -Recurse -Force
Copy-Item (Join-Path $Src "desktop-plugins\community-hub") (Join-Path $HermesHome "desktop-plugins\") -Recurse -Force
Copy-Item (Join-Path $Src "skills\community-hub-operator") (Join-Path $HermesHome "skills\social-media\") -Recurse -Force

Write-Host "Installed Community Hub plugins & operator skill into $HermesHome."
