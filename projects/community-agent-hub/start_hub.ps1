$ErrorActionPreference = "Stop"
$Root = "D:\hermesagent\projects\community-agent-hub"
$Py = "D:\hermesagent\data\tools\python-3.14.9+20261021-win32-x64\python.exe"
$env:HERMES_HOME = "D:\hermesagent\data"
$env:PYTHONPATH = $Root

Start-Process "http://127.0.0.1:8787"
& $Py -m hub.server --host 127.0.0.1 --port 8787 --root $Root --hermes-home "D:\hermesagent\data"
