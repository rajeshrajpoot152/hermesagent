"""Shared HTTP & FastAPI business handlers for Multi-Company & Per-Project Community Hub."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from .auto_sync import bulk_import_bundle, sync_inbox_folders
from .daily_analyzer import analyze_company_opportunities
from .data_ingestor import (
    import_old_posts_data,
    import_projects_data,
    import_search_console_data,
    sync_website_snapshot,
)
from .one_click import (
    batch_publish_safe_posts,
    batch_send_whatsapp_replies,
    run_full_daily_cycle,
)
from .post_generator import generate_daily_posts_all_companies, generate_daily_posts_for_company
from .publisher import publish_daily_post
from .store import HubStore
from .watchdog import audit_system_health
from .whatsapp_hub import approve_and_send_whatsapp, handle_inbound_webhook


def _opt_int(val: Any) -> Optional[int]:
    if val is None or val == "":
        return None
    return int(val)


def get_company_knowledge(store: HubStore, company_id: str, project_id: Optional[int] = None) -> Dict[str, Any]:
    if not store.get_company(company_id):
        raise ValueError(f"Unknown company '{company_id}'")
    return {
        "company_id": company_id,
        "project_id": project_id,
        "projects": store.list_projects(company_id),
        "search_insights": store.list_search_insights(company_id, limit=120, project_id=project_id),
        "old_posts": store.list_old_posts(company_id, limit=120, project_id=project_id),
        "website_snapshot": store.get_website_snapshot(company_id, project_id=project_id),
        "opportunities": analyze_company_opportunities(store, company_id=company_id, project_id=project_id, max_topics=8),
    }


def import_company_data(store: HubStore, company_id: str, kind: str, body: Dict[str, Any]) -> Dict[str, Any]:
    raw_text = body.get("raw_text") or body.get("csv_text") or body.get("text")
    rows = body.get("rows")
    project_id = _opt_int(body.get("project_id"))
    if kind in ("gsc", "bing"):
        return import_search_console_data(
            store, company_id=company_id, source=kind, raw_text=raw_text, rows=rows, project_id=project_id
        )
    if kind == "projects":
        return import_projects_data(store, company_id=company_id, raw_text=raw_text, rows=rows)
    if kind == "old-posts":
        return import_old_posts_data(
            store,
            company_id=company_id,
            raw_text=raw_text,
            rows=rows,
            default_platform=body.get("default_platform", "linkedin"),
            project_id=project_id,
        )
    raise ValueError(f"Unsupported import kind '{kind}'")


def run_daily_generation(store: HubStore, hermes_home: Path, body: Dict[str, Any]) -> Dict[str, Any]:
    cid = (body.get("company_id") or "").strip()
    pid = _opt_int(body.get("project_id"))
    platforms = body.get("platforms") or None
    scheduled_date = body.get("scheduled_date") or None
    use_llm = bool(body.get("use_llm", True))
    allow_auto_publish = bool(body.get("allow_auto_publish", False))
    if cid:
        return generate_daily_posts_for_company(
            store,
            company_id=cid,
            project_id=pid,
            platforms=platforms,
            scheduled_date=scheduled_date,
            hermes_home=hermes_home,
            use_llm=use_llm,
            allow_auto_publish=allow_auto_publish,
        )
    return generate_daily_posts_all_companies(
        store,
        platforms=platforms,
        scheduled_date=scheduled_date,
        hermes_home=hermes_home,
        use_llm=use_llm,
        allow_auto_publish=allow_auto_publish,
        per_project=bool(body.get("per_project", True)),
    )


def approve_or_publish_post(store: HubStore, hermes_home: Path, post_id: int, body: Dict[str, Any]) -> Dict[str, Any]:
    if any(k in body for k in ("title", "body", "hashtags", "media_url")):
        store.update_daily_post_content(
            post_id,
            title=body.get("title"),
            body=body.get("body"),
            hashtags=body.get("hashtags"),
            media_url=body.get("media_url"),
        )
    if body.get("publish"):
        post = publish_daily_post(store, post_id=post_id, hermes_home=hermes_home)
    else:
        post = store.approve_daily_post(
            post_id,
            mark_published=bool(body.get("mark_published", False)),
            external_url=str(body.get("external_url", "")),
        )
    return {"post": post}


def sync_company_website(store: HubStore, company_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    snapshot = sync_website_snapshot(
        store,
        company_id=company_id,
        url=body.get("url") or None,
        html_override=body.get("html_override") or None,
        project_id=_opt_int(body.get("project_id")),
    )
    return {"website_snapshot": snapshot}


def run_one_click_all(store: HubStore, hermes_home: Path, body: Dict[str, Any]) -> Dict[str, Any]:
    return run_full_daily_cycle(
        store,
        hermes_home=hermes_home,
        company_id=(body.get("company_id") or "").strip() or None,
        project_id=_opt_int(body.get("project_id")),
        platforms=body.get("platforms") or None,
        scheduled_date=body.get("scheduled_date") or None,
        allow_auto_publish=bool(body.get("allow_auto_publish", False)),
        use_llm=bool(body.get("use_llm", True)),
        sync_websites=bool(body.get("sync_websites", True)),
    )


def run_one_click_publish_safe(store: HubStore, hermes_home: Path, body: Dict[str, Any]) -> Dict[str, Any]:
    return batch_publish_safe_posts(
        store,
        hermes_home=hermes_home,
        company_id=(body.get("company_id") or "").strip() or None,
        project_id=_opt_int(body.get("project_id")),
    )


def run_one_click_send_whatsapp(store: HubStore, hermes_home: Path, body: Dict[str, Any]) -> Dict[str, Any]:
    return batch_send_whatsapp_replies(
        store,
        hermes_home=hermes_home,
        company_id=(body.get("company_id") or "").strip() or None,
        project_id=_opt_int(body.get("project_id")),
    )


def handle_bulk_import(store: HubStore, body: Dict[str, Any]) -> Dict[str, Any]:
    return bulk_import_bundle(store, body)


def handle_inbox_sync(store: HubStore, body: Dict[str, Any]) -> Dict[str, Any]:
    return sync_inbox_folders(
        store,
        company_id=(body.get("company_id") or "").strip() or None,
        project_id=_opt_int(body.get("project_id")),
    )


def get_system_health(store: HubStore, hermes_home: Path) -> Dict[str, Any]:
    return audit_system_health(store, hermes_home=hermes_home)


def handle_whatsapp_inbound(store: HubStore, hermes_home: Path, body: Dict[str, Any]) -> Dict[str, Any]:
    return handle_inbound_webhook(
        store,
        body,
        hermes_home=hermes_home,
        use_llm=bool(body.get("use_llm", True)),
    )


def approve_whatsapp_item(store: HubStore, hermes_home: Path, msg_id: int, body: Dict[str, Any]) -> Dict[str, Any]:
    row = approve_and_send_whatsapp(
        store,
        msg_id=msg_id,
        hermes_home=hermes_home,
        edited_reply=body.get("edited_reply"),
        send_api=bool(body.get("send_api", False)),
    )
    return {"message": row}
