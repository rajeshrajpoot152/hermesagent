param(
  [string]$HermesHome = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = $PSScriptRoot
if (-not $HermesHome) {
  $HermesHome = Join-Path $RepoRoot "data"
}

Write-Host "==> 1. Checking upstream Hermes Agent (app/)..."
if (Test-Path (Join-Path $RepoRoot ".gitmodules")) {
  git -C $RepoRoot submodule update --init --recursive
}
if (-not (Test-Path (Join-Path $RepoRoot "app\cli.py"))) {
  Write-Host "    Cloning upstream NousResearch/hermes-agent into app/..."
  git clone --filter=blob:none https://github.com/NousResearch/hermes-agent.git (Join-Path $RepoRoot "app")
}

Write-Host "==> 2. Preparing HERMES_HOME ($HermesHome)..."
New-Item -ItemType Directory -Force -Path $HermesHome | Out-Null
$EnvPath = Join-Path $HermesHome ".env"
$EnvTemplate = Join-Path $RepoRoot "projects\community-agent-hub\templates\hermes.env.example"
if (-not (Test-Path $EnvPath)) {
  Copy-Item $EnvTemplate $EnvPath
  Write-Host "    Created $EnvPath from template. Add your GEMINI_API_KEY there!"
} else {
  Write-Host "    Existing $EnvPath preserved."
}

Write-Host "==> 3. Installing Community Hub plugins & operator skill..."
& (Join-Path $RepoRoot "projects\community-agent-hub\scripts\install_hermes_plugin.ps1") -HermesHome $HermesHome

Write-Host ""
Write-Host "Setup complete! Next steps on this PC:"
Write-Host "  1. Add your GEMINI_API_KEY (and any social API tokens) in: $EnvPath"
Write-Host "  2. Launch Hub Dashboard: $RepoRoot\projects\community-agent-hub\start_hub.bat"
Write-Host "  3. (Optional) Register 9 AM daily task: $RepoRoot\projects\community-agent-hub\scripts\register_daily_task.ps1"
