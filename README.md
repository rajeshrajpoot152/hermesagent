# Hermes Multi-Company & Per-Project Community Agent Hub

Portable multi-PC repository containing:
- `app/` — Upstream **Hermes Agent** (`NousResearch/hermes-agent` submodule)
- `projects/community-agent-hub/` — Multi-Company & Per-Project Marketing Hub (daily GSC/Bing/Project analyzer, concurrent writer, humanizer quality guard, official API publishers, WhatsApp Cloud receptionist, watchdog, one-click control center, and web dashboard)
- `projects/community-agent-hub/hermes-integration/` — Hermes Desktop & Web Dashboard plugin + `community-hub-operator` skill (`SKILL.md`)
- `projects/community-agent-hub/templates/` — Ready-to-fill JSON/CSV templates and `hermes.env.example`
- `setup_new_pc.ps1` — 1-click bootstrap script when moving to a new Windows PC

## Setup on Any New PC
```powershell
git clone --recursive https://github.com/rajeshrajpoot152/hermesagent.git
cd hermesagent
powershell -ExecutionPolicy Bypass -File .\setup_new_pc.ps1
```
1. Add your `GEMINI_API_KEY` (and any per-company tokens) in `data\.env`.
2. Double-click `projects\community-agent-hub\start_hub.bat` to open `http://127.0.0.1:8787` (or open **Community Hub** in Hermes Desktop).
3. Run tests:
   ```powershell
   python -m unittest discover -s projects/community-agent-hub/tests -v
   ```
