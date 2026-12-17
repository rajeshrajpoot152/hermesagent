param(
  [string]$HermesHome = ""
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path $PSScriptRoot -Parent
$RepoRoot = Split-Path (Split-Path $ProjectRoot -Parent) -Parent
if (-not $HermesHome) {
  $HermesHome = if ($env:HERMES_HOME) { $env:HERMES_HOME } else { Join-Path $RepoRoot "data" }
}
$Src = Resolve-Path (Join-Path $ProjectRoot "hermes-integration")

New-Item -ItemType Directory -Force -Path (Join-Path $HermesHome "plugins"), (Join-Path $HermesHome "desktop-plugins"), (Join-Path $HermesHome "skills\social-media") | Out-Null
Copy-Item (Join-Path $Src "plugins\community-hub") (Join-Path $HermesHome "plugins\") -Recurse -Force
Copy-Item (Join-Path $Src "desktop-plugins\community-hub") (Join-Path $HermesHome "desktop-plugins\") -Recurse -Force
Copy-Item (Join-Path $Src "skills\community-hub-operator") (Join-Path $HermesHome "skills\social-media\") -Recurse -Force

Write-Host "Installed Community Hub plugins & operator skill into $HermesHome."
