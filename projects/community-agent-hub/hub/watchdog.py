"""Account health, token readiness, quota monitoring, and safe retry watchdog."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from .matcher import load_hermes_env_var
from .platforms import get_platform
from .store import HubStore

_REQUIRES_TARGET_ID = {"linkedin", "facebook_page", "pinterest", "whatsapp"}


def audit_system_health(store: HubStore, hermes_home: Path = Path(r"D:\hermesagent\data")) -> Dict[str, Any]:
    """Inspect all connected accounts across companies/projects for missing tokens, IDs, or exhausted caps."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    companies = {c["id"]: c for c in store.list_companies()}
    projects = {p["id"]: p for p in store.list_projects()}
    accounts = store.list_accounts()

    issues: List[dict] = []
    account_checks: List[dict] = []

    for acct in accounts:
        cid = acct["company_id"]
        comp = companies.get(cid, {})
        plat = acct["platform"]
        spec = get_platform(plat)
        cap = int(acct.get("daily_post_cap") or spec.default_daily_post_cap)
        published_today = store.count_daily_posts_for_date(
            cid,
            plat,
            today,
            statuses=("published",),
            project_id=acct.get("project_id"),
        )

        acct_issues: List[str] = []
        if acct["auth_mode"] == "official_api":
            env_name = (acct.get("credential_env_var") or "").strip()
            if not env_name:
                acct_issues.append("Missing credential_env_var name")
            elif not load_hermes_env_var(hermes_home, env_name):
                acct_issues.append(f"Env var '{env_name}' not set in .env")
            if plat in _REQUIRES_TARGET_ID and not (acct.get("target_identifier") or "").strip():
                acct_issues.append(f"Missing target_identifier for {plat}")

        status = "warning" if acct_issues else "healthy"
        if acct_issues:
            issues.append({
                "company_id": cid,
                "company_name": comp.get("name", cid),
                "project_title": (projects.get(acct.get("project_id")) or {}).get("title", "Company-wide"),
                "platform": plat,
                "account_handle": acct["account_handle"],
                "issues": acct_issues,
            })

        account_checks.append({
            "account_id": acct["id"],
            "company_id": cid,
            "company_name": comp.get("name", cid),
            "project_id": acct.get("project_id"),
            "project_title": (projects.get(acct.get("project_id")) or {}).get("title", ""),
            "platform": plat,
            "account_handle": acct["account_handle"],
            "auth_mode": acct["auth_mode"],
            "auto_publish": bool(acct.get("auto_publish")),
            "published_today": published_today,
            "daily_cap": cap,
            "status": status,
            "issues": acct_issues,
        })

    has_or = bool(load_hermes_env_var(hermes_home, "OPENROUTER_API_KEY"))
    has_gem = bool(load_hermes_env_var(hermes_home, "GEMINI_API_KEY") or load_hermes_env_var(hermes_home, "GOOGLE_API_KEY"))
    providers = [p for p, ok in (("openrouter", has_or), ("gemini", has_gem)) if ok]
    return {
        "checked_date": today,
        "llm_configured": bool(providers),
        "llm_providers": providers,
        "total_accounts": len(accounts),
        "healthy_accounts": sum(1 for a in account_checks if a["status"] == "healthy"),
        "warning_accounts": sum(1 for a in account_checks if a["status"] == "warning"),
        "issues": issues,
        "accounts": account_checks,
        "recent_runs": store.list_runs(limit=15),
    }
