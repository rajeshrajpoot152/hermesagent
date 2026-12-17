# Hermes Multi-Company & Per-Project Community Agent Hub

Custom plugins, skills, and standalone web dashboard built on top of Hermes Agent for managing isolated multi-company & per-project marketing, daily SEO/project content generation, and WhatsApp/social engagement safely.

## Structure
- `projects/community-agent-hub/hub/` — Core Python engine, daily analyzer, concurrent post generator, quality guard, WhatsApp Cloud receptionist, watchdog, one-click orchestrator, and HTTP server.
- `projects/community-agent-hub/hub/static/index.html` — Standalone Web Dashboard (`http://127.0.0.1:8787`).
- `projects/community-agent-hub/hermes-integration/` — Hermes Desktop & Web Dashboard plugin (`plugins/community-hub`, `desktop-plugins/community-hub`) + `community-hub-operator` skill (`SKILL.md`).
- `projects/community-agent-hub/templates/` — Ready-to-fill JSON/CSV templates for bulk onboarding, GSC, Bing, projects, and old posts.
- `projects/community-agent-hub/scripts/` — Daily Windows Task Scheduler helper (`register_daily_task.ps1`) and Hermes plugin installer (`install_hermes_plugin.ps1`).
- `projects/community-agent-hub/tests/` — Automated test suite (`test_hub.py`).

## Quick Start
1. Set your API keys (e.g. `GEMINI_API_KEY`, per-company social tokens) in `HERMES_HOME/.env`.
2. *(Optional)* Install the Hermes Desktop plugin & skill into `HERMES_HOME`:
   ```powershell
   powershell -ExecutionPolicy Bypass -File projects/community-agent-hub/scripts/install_hermes_plugin.ps1
   ```
3. Run `projects/community-agent-hub/start_hub.bat` to open the dashboard at `http://127.0.0.1:8787`, or open **Community Hub** inside Hermes Desktop.
4. Run tests:
   ```powershell
   python -m unittest discover -s projects/community-agent-hub/tests -v
   ```
