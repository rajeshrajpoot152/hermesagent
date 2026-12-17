$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$RepoRoot = Split-Path (Split-Path $Root -Parent) -Parent
$HermesHome = if ($env:HERMES_HOME) { $env:HERMES_HOME } else { Join-Path $RepoRoot "data" }

$BundledPy = Get-ChildItem -Path (Join-Path $HermesHome "tools") -Filter "python.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName
if ($BundledPy) {
    $Py = $BundledPy
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $Py = "python"
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
    $Py = "py"
} else {
    throw "Python executable not found. Install Python 3.11+ or run Hermes setup first."
}

$env:HERMES_HOME = $HermesHome
$env:COMMUNITY_HUB_ROOT = $Root
$env:PYTHONPATH = $Root

Start-Process "http://127.0.0.1:8787"
if ($Py -eq "py") {
    & py -3 -m hub.server --host 127.0.0.1 --port 8787 --root $Root --hermes-home $HermesHome
} else {
    & $Py -m hub.server --host 127.0.0.1 --port 8787 --root $Root --hermes-home $HermesHome
}
