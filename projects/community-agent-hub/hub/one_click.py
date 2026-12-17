"""One-click orchestration: full daily cycle, batch safe publishing, and batch WhatsApp dispatch."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from .auto_sync import sync_inbox_folders
from .data_ingestor import sync_website_snapshot
from .matcher import load_hermes_env_var
from .post_generator import generate_daily_posts_all_companies, generate_daily_posts_for_company
from .publisher import TransportFn, publish_daily_post
from .store import HubStore, utc_now
from .watchdog import audit_system_health
from .whatsapp_hub import approve_and_send_whatsapp


def run_full_daily_cycle(
    store: HubStore,
    *,
    hermes_home: Path = Path(r"D:\hermesagent\data"),
    company_id: Optional[str] = None,
    project_id: Optional[int] = None,
    platforms: Optional[List[str]] = None,
    scheduled_date: Optional[str] = None,
    allow_auto_publish: bool = False,
    use_llm: bool = True,
    sync_websites: bool = True,
) -> Dict[str, Any]:
    """One-Click Full Cycle: Inbox Sync -> Website Sync -> Per-Project Daily Analysis & Posts -> Watchdog."""
    started = utc_now()
    inbox_res = sync_inbox_folders(store, company_id=company_id, project_id=project_id)

    website_synced = 0
    website_warnings: List[dict] = []
    if sync_websites:
        comps = [store.get_company(company_id)] if company_id else store.list_companies()
        for comp in comps:
            if not comp or comp.get("agent_status") != "active" or not (comp.get("website") or "").startswith("http"):
                continue
            try:
                sync_website_snapshot(store, company_id=comp["id"], project_id=project_id)
                website_synced += 1
            except Exception as exc:
                website_warnings.append({"company_id": comp["id"], "warning": str(exc)})

    if company_id:
        projects = store.list_projects(company_id)
        if project_id is not None:
            gen_res = generate_daily_posts_for_company(
                store,
                company_id=company_id,
                project_id=project_id,
                platforms=platforms,
                scheduled_date=scheduled_date,
                hermes_home=hermes_home,
                use_llm=use_llm,
                allow_auto_publish=allow_auto_publish,
            )
            total_created = gen_res.get("created_count", 0)
        elif projects:
            per_proj_results = [
                generate_daily_posts_for_company(
                    store,
                    company_id=company_id,
                    project_id=int(p["id"]),
                    platforms=platforms,
                    scheduled_date=scheduled_date,
                    hermes_home=hermes_home,
                    use_llm=use_llm,
                    allow_auto_publish=allow_auto_publish,
                )
                for p in projects
            ]
            total_created = sum(r.get("created_count", 0) for r in per_proj_results)
            gen_res = {"company_id": company_id, "projects_processed": len(per_proj_results), "total_created": total_created, "results": per_proj_results}
        else:
            gen_res = generate_daily_posts_for_company(
                store,
                company_id=company_id,
                platforms=platforms,
                scheduled_date=scheduled_date,
                hermes_home=hermes_home,
                use_llm=use_llm,
                allow_auto_publish=allow_auto_publish,
            )
            total_created = gen_res.get("created_count", 0)
    else:
        gen_res = generate_daily_posts_all_companies(
            store,
            platforms=platforms,
            scheduled_date=scheduled_date,
            hermes_home=hermes_home,
            use_llm=use_llm,
            allow_auto_publish=allow_auto_publish,
            per_project=True,
        )
        total_created = gen_res.get("total_created", 0)

    health = audit_system_health(store, hermes_home=hermes_home)
    scope = f"{company_id or 'all'}:{project_id or 'all'}"
    summary = {
        "files_synced": inbox_res["files_processed"],
        "websites_synced": website_synced,
        "total_created": total_created,
        "warning_accounts": health["warning_accounts"],
    }
    run_log = store.record_run(
        run_type="one_click_daily_cycle",
        scope=scope,
        status="ok",
        summary=summary,
        started_at=started,
    )
    return {
        "run": run_log,
        "inbox_sync": inbox_res,
        "websites_synced": website_synced,
        "website_warnings": website_warnings,
        "generation": gen_res,
        "health": health,
        "total_created": total_created,
    }


def batch_publish_safe_posts(
    store: HubStore,
    *,
    hermes_home: Path = Path(r"D:\hermesagent\data"),
    company_id: Optional[str] = None,
    project_id: Optional[int] = None,
    transport: Optional[TransportFn] = None,
) -> Dict[str, Any]:
    """One-Click publish all eligible official_api drafts/approved posts that have tokens and quota."""
    candidates = []
    for st in ("approved", "draft"):
        candidates.extend(
            store.list_daily_posts(company_id=company_id, project_id=project_id, status=st, limit=200)
        )

    published: List[dict] = []
    skipped: List[dict] = []

    for post in candidates:
        if post.get("compliance_mode") != "official_api" or not post.get("account_id"):
            continue
        env_name = (post.get("credential_env_var") or "").strip()
        if not env_name or not load_hermes_env_var(hermes_home, env_name):
            skipped.append({"post_id": post["id"], "platform": post["platform"], "reason": f"Missing token '{env_name or 'unset'}'"})
            continue
        try:
            pub = publish_daily_post(store, post_id=int(post["id"]), hermes_home=hermes_home, transport=transport)
            published.append(pub)
        except Exception as exc:
            skipped.append({"post_id": post["id"], "platform": post["platform"], "reason": str(exc)})

    return {"published_count": len(published), "skipped_count": len(skipped), "published": published, "skipped": skipped}


def batch_send_whatsapp_replies(
    store: HubStore,
    *,
    hermes_home: Path = Path(r"D:\hermesagent\data"),
    company_id: Optional[str] = None,
    project_id: Optional[int] = None,
    transport: Optional[TransportFn] = None,
) -> Dict[str, Any]:
    """One-Click send all approved WhatsApp replies via each company's Cloud API credentials."""
    approved = store.list_whatsapp_messages(company_id=company_id, project_id=project_id, status="approved", limit=100)
    sent: List[dict] = []
    errors: List[dict] = []
    for msg in approved:
        try:
            sent.append(
                approve_and_send_whatsapp(
                    store,
                    msg_id=int(msg["id"]),
                    hermes_home=hermes_home,
                    send_api=True,
                    transport=transport,
                )
            )
        except Exception as exc:
            errors.append({"msg_id": msg["id"], "error": str(exc)})
    return {"sent_count": len(sent), "error_count": len(errors), "sent": sent, "errors": errors}
