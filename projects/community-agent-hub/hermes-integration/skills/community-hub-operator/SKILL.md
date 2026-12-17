---
name: community-hub-operator
description: Operate the 5-Agent Multi-Company & Per-Project Community Hub safely with One-Click automation, WhatsApp Cloud lead triage, and strict anti-ban isolation.
---

# Community Hub Operator Skill (5-Agent Fleet)

Operates `D:\hermesagent\projects\community-agent-hub` with **Company + Project isolation (`company_id` + `project_id`)**.

## The 5 Automated Agents
1. **Master Data & Project Analyzer (`auto_sync.py` + `daily_analyzer.py`):** Syncs `companies/<cid>/inbox/` and `companies/<cid>/projects/<slug>/inbox/` (`gsc.csv`, `bing.csv`, `projects.csv`, `old_posts.csv`) and ranks non-duplicate topics per project.
2. **Concurrent Content & Humanizer Writer (`post_generator.py` + `quality_guard.py`):** Drafts platform-native posts concurrently, strips AI clichés, and enforces per-platform length/hashtag caps.
3. **One-Click Safe Publisher & Watchdog (`one_click.py` + `publisher.py` + `watchdog.py`):** Publishes `official_api` posts within daily caps and checks `.env` tokens + `target_identifier` health.
4. **WhatsApp & LinkedIn Receptionist (`whatsapp_hub.py` + `matcher.py`):** Routes incoming Meta WhatsApp Cloud messages by `phone_number_id` to exact owning company/project, qualifies IT leads, and drafts replies.
5. **Per-Company & Per-Project Self-Improver (`self_improve.py`):** Stores edits/rejections separately inside each company/project `lessons.md`.

## One-Click CLI & Daily Schedule
```powershell
# Run full daily cycle (inbox sync + websites + per-project analysis & drafts + watchdog):
D:\hermesagent\data\tools\python-3.14.9+20261021-win32-x64\python.exe -m hub.daily_digest --root D:\hermesagent\projects\community-agent-hub --hermes-home D:\hermesagent\data

# Register automated 9:00 AM daily run in Windows Task Scheduler:
powershell -ExecutionPolicy Bypass -File D:\hermesagent\projects\community-agent-hub\scripts\register_daily_task.ps1 -Time "09:00"
```

## Anti-Ban Rules (Never Violate)
- **Auto-publish ONLY** on `dev_to`, `facebook_page`, `linkedin` (Company Pages), `pinterest`, and `whatsapp` (Cloud API 24h replies).
- **Never run browser bots** on `quora`, `medium`, `reddit`, `facebook` (Groups), `product_hunt`, or LinkedIn personal profiles.
- **No Trustpilot** in this workspace.
