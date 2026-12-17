"""Hermes Dashboard/Desktop backend plugin API for Multi-Company Community Engagement Hub.

Mounted at /api/plugins/community-hub/ inside Hermes Desktop & Web Dashboard.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse

def _resolve_hub_root() -> Path:
    env_root = os.environ.get("COMMUNITY_HUB_ROOT", "").strip()
    if env_root:
        return Path(env_root)
    # <repo>/data/plugins/community-hub/dashboard/plugin_api.py -> <repo>/projects/community-agent-hub
    candidate = Path(__file__).resolve().parents[4] / "projects" / "community-agent-hub"
    if candidate.is_dir():
        return candidate
    return Path(r"D:\hermesagent\projects\community-agent-hub")


HUB_ROOT = _resolve_hub_root()
if str(HUB_ROOT) not in sys.path:
    sys.path.insert(0, str(HUB_ROOT))

from hub.api_actions import (  # noqa: E402
    approve_or_publish_post,
    approve_whatsapp_item,
    get_company_knowledge,
    get_system_health,
    handle_bulk_import,
    handle_inbox_sync,
    handle_whatsapp_inbound,
    import_company_data,
    run_daily_generation,
    run_one_click_all,
    run_one_click_publish_safe,
    run_one_click_send_whatsapp,
    sync_company_website,
)
from hub.whatsapp_hub import verify_whatsapp_webhook  # noqa: E402
from hub.matcher import analyze_and_draft  # noqa: E402
from hub.platforms import list_platforms  # noqa: E402
from hub.seed import seed_if_empty  # noqa: E402
from hub.self_improve import record_engagement_feedback, teach_company_agent  # noqa: E402
from hub.store import ComplianceViolationError, CrossCompanyViolationError, HubStore  # noqa: E402

router = APIRouter()


def _store() -> HubStore:
    store = HubStore(HUB_ROOT)
    seed_if_empty(store)
    return store


def _hermes_home() -> Path:
    env_home = os.environ.get("HERMES_HOME", "").strip()
    if env_home:
        return Path(env_home)
    # <hermes_home>/plugins/community-hub/dashboard/plugin_api.py -> <hermes_home>
    return Path(__file__).resolve().parents[3]


@router.get("/health")
async def health() -> Dict[str, Any]:
    return {"ok": True, "root_dir": str(HUB_ROOT)}


@router.get("/platforms")
async def get_platforms() -> Dict[str, Any]:
    return {"platforms": list_platforms()}


@router.get("/overview")
async def get_overview() -> Dict[str, Any]:
    return _store().get_overview()


@router.get("/companies")
async def get_companies() -> Dict[str, Any]:
    store = _store()
    companies = store.list_companies()
    for c in companies:
        c["products"] = store.list_products(c["id"])
        c["accounts"] = store.list_accounts(c["id"])
        c["communities"] = store.list_communities(c["id"])
        c["learnings"] = store.list_learnings(c["id"], limit=20)
    return {"companies": companies}


@router.post("/companies")
async def create_company(body: Dict[str, Any]) -> Dict[str, Any]:
    try:
        company = _store().create_company(
            name=body["name"],
            company_id=body.get("company_id"),
            website=body.get("website", ""),
            tagline=body.get("tagline", ""),
            profile_summary=body.get("profile_summary", ""),
            brand_voice=body.get("brand_voice", "helpful, honest, practical"),
            policies=body.get("policies", ""),
            pricing_summary=body.get("pricing_summary", ""),
        )
        return {"company": company}
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/companies/{company_id}")
async def delete_company(company_id: str) -> Dict[str, Any]:
    _store().delete_company(company_id)
    return {"deleted": company_id}


@router.post("/companies/{company_id}/status")
async def toggle_status(company_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    try:
        company = _store().toggle_agent_status(company_id, body["status"])
        return {"company": company}
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/companies/{company_id}/products")
async def add_product(company_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    try:
        prod = _store().add_product(
            company_id=company_id,
            name=body["name"],
            category=body.get("category", "product"),
            url=body.get("url", ""),
            description=body.get("description", ""),
            features=body.get("features", ""),
            keywords=body.get("keywords", ""),
            faqs=body.get("faqs", ""),
        )
        return {"product": prod}
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/companies/{company_id}/teach")
async def teach_company(company_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    try:
        event = teach_company_agent(
            _store(),
            company_id=company_id,
            teaching=body["teaching"],
            category=body.get("category", "user_teaching"),
        )
        return {"learning": event}
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/accounts")
async def get_accounts(company_id: Optional[str] = Query(None), project_id: Optional[int] = Query(None)) -> Dict[str, Any]:
    return {"accounts": _store().list_accounts(company_id, project_id=project_id)}


@router.get("/projects")
async def get_projects(company_id: Optional[str] = Query(None)) -> Dict[str, Any]:
    return {"projects": _store().list_projects(company_id)}


@router.post("/accounts")
async def add_account(body: Dict[str, Any]) -> Dict[str, Any]:
    try:
        pid_val = body.get("project_id")
        acct = _store().add_account(
            company_id=body["company_id"],
            project_id=int(pid_val) if pid_val else None,
            platform=body["platform"],
            account_handle=body["account_handle"],
            display_name=body.get("display_name", ""),
            auth_mode=body.get("auth_mode") or None,
            credential_env_var=body.get("credential_env_var", ""),
            approval_required=bool(body.get("approval_required", True)),
            auto_publish=bool(body.get("auto_publish", False)),
            auto_reply=bool(body.get("auto_reply", False)),
            daily_post_cap=body.get("daily_post_cap"),
            daily_reply_cap=int(body.get("daily_reply_cap", 10)),
            target_identifier=body.get("target_identifier", ""),
        )
        return {"account": acct}
    except (CrossCompanyViolationError, ComplianceViolationError) as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/companies/clear-samples")
async def clear_samples() -> Dict[str, Any]:
    return {"removed": _store().clear_sample_companies()}


@router.post("/bulk-import")
async def bulk_import(body: Dict[str, Any]) -> Dict[str, Any]:
    try:
        return handle_bulk_import(_store(), body)
    except (CrossCompanyViolationError, ComplianceViolationError) as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/inbox/sync")
async def inbox_sync(body: Dict[str, Any]) -> Dict[str, Any]:
    return handle_inbox_sync(_store(), body)


@router.post("/one-click/run-all")
async def one_click_run_all(body: Dict[str, Any]) -> Dict[str, Any]:
    return run_one_click_all(_store(), _hermes_home(), body)


@router.post("/one-click/publish-safe")
async def one_click_publish_safe(body: Dict[str, Any]) -> Dict[str, Any]:
    return run_one_click_publish_safe(_store(), _hermes_home(), body)


@router.post("/one-click/send-whatsapp")
async def one_click_send_whatsapp(body: Dict[str, Any]) -> Dict[str, Any]:
    return run_one_click_send_whatsapp(_store(), _hermes_home(), body)


@router.get("/health/accounts")
async def health_accounts() -> Dict[str, Any]:
    return get_system_health(_store(), _hermes_home())


@router.get("/runs")
async def list_runs() -> Dict[str, Any]:
    return {"runs": _store().list_runs()}


@router.get("/whatsapp/inbox")
async def whatsapp_inbox(
    company_id: Optional[str] = Query(None),
    project_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
) -> Dict[str, Any]:
    return {"messages": _store().list_whatsapp_messages(company_id=company_id, project_id=project_id, status=status)}


@router.get("/webhooks/whatsapp", response_class=PlainTextResponse)
async def whatsapp_webhook_verify(
    hub_mode: str = Query("", alias="hub.mode"),
    hub_verify_token: str = Query("", alias="hub.verify_token"),
    hub_challenge: str = Query("", alias="hub.challenge"),
) -> str:
    try:
        return verify_whatsapp_webhook(hub_mode, hub_verify_token, hub_challenge, _hermes_home())
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/webhooks/whatsapp")
async def whatsapp_webhook_inbound(body: Dict[str, Any]) -> Dict[str, Any]:
    try:
        return handle_whatsapp_inbound(_store(), _hermes_home(), body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/whatsapp/{msg_id}/approve")
async def whatsapp_approve(msg_id: int, body: Dict[str, Any]) -> Dict[str, Any]:
    try:
        return approve_whatsapp_item(_store(), _hermes_home(), msg_id, body)
    except (CrossCompanyViolationError, ComplianceViolationError) as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/whatsapp/{msg_id}/ignore")
async def whatsapp_ignore(msg_id: int) -> Dict[str, Any]:
    try:
        return {"message": _store().update_whatsapp_message(msg_id, status="ignored")}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/companies/{company_id}/knowledge")
async def company_knowledge(company_id: str, project_id: Optional[int] = Query(None)) -> Dict[str, Any]:
    try:
        return get_company_knowledge(_store(), company_id, project_id=project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/companies/{company_id}/import/{kind}")
async def import_data(company_id: str, kind: str, body: Dict[str, Any]) -> Dict[str, Any]:
    try:
        return import_company_data(_store(), company_id, kind, body)
    except (CrossCompanyViolationError, ComplianceViolationError) as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/companies/{company_id}/sync-website")
async def sync_website(company_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    try:
        return sync_company_website(_store(), company_id, body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/posts")
async def get_posts(
    company_id: Optional[str] = Query(None),
    project_id: Optional[int] = Query(None),
    platform: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    scheduled_date: Optional[str] = Query(None),
) -> Dict[str, Any]:
    rows = _store().list_daily_posts(
        company_id=company_id, project_id=project_id, platform=platform, status=status, scheduled_date=scheduled_date
    )
    return {"posts": rows}


@router.post("/analyze-daily")
async def analyze_daily(body: Dict[str, Any]) -> Dict[str, Any]:
    try:
        return run_daily_generation(_store(), _hermes_home(), body)
    except (CrossCompanyViolationError, ComplianceViolationError) as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/posts/{post_id}/approve")
async def approve_post(post_id: int, body: Dict[str, Any]) -> Dict[str, Any]:
    try:
        return approve_or_publish_post(_store(), _hermes_home(), post_id, body)
    except (CrossCompanyViolationError, ComplianceViolationError) as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/posts/{post_id}/reject")
async def reject_post(post_id: int, body: Dict[str, Any]) -> Dict[str, Any]:
    try:
        return {"post": _store().reject_daily_post(post_id, reason=body.get("reason", ""))}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/communities")
async def get_communities(company_id: Optional[str] = Query(None)) -> Dict[str, Any]:
    return {"communities": _store().list_communities(company_id)}


@router.post("/communities")
async def add_community(body: Dict[str, Any]) -> Dict[str, Any]:
    try:
        comm = _store().add_community(
            company_id=body["company_id"],
            platform=body["platform"],
            name=body["name"],
            url=body.get("url", ""),
            joined_status=body.get("joined_status", "authorized"),
            rules_notes=body.get("rules_notes", ""),
        )
        return {"community": comm}
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/engagements")
async def get_engagements(
    company_id: Optional[str] = Query(None),
    platform: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
) -> Dict[str, Any]:
    rows = _store().list_engagements(company_id=company_id, platform=platform, status=status)
    return {"engagements": rows}


@router.post("/analyze")
async def analyze(body: Dict[str, Any]) -> Dict[str, Any]:
    try:
        return analyze_and_draft(
            _store(),
            platform=body["platform"],
            community_name=body.get("community_name", ""),
            thread_title=body["thread_title"],
            inbound_message=body["inbound_message"],
            thread_url=body.get("thread_url", ""),
            author_name=body.get("author_name", ""),
            company_id=body.get("company_id") or None,
            hermes_home=_hermes_home(),
            use_llm=bool(body.get("use_llm", True)),
        )
    except (CrossCompanyViolationError, ComplianceViolationError) as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/engagements/{eid}/approve")
async def approve(eid: int, body: Dict[str, Any]) -> Dict[str, Any]:
    store = _store()
    before = store.get_engagement(eid)
    if not before:
        raise HTTPException(status_code=404, detail=f"Engagement #{eid} not found")
    try:
        edited = body.get("edited_reply")
        updated = store.approve_engagement(
            eid,
            edited_reply=edited,
            mark_sent=bool(body.get("mark_sent", False)),
        )
        learning = record_engagement_feedback(
            store,
            engagement=before,
            decision="approved",
            edited_reply=edited,
        )
        return {"engagement": updated, "learning": learning}
    except (CrossCompanyViolationError, ComplianceViolationError) as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/engagements/{eid}/reject")
async def reject(eid: int, body: Dict[str, Any]) -> Dict[str, Any]:
    store = _store()
    before = store.get_engagement(eid)
    if not before:
        raise HTTPException(status_code=404, detail=f"Engagement #{eid} not found")
    reason = body.get("reason", "")
    updated = store.reject_engagement(eid, reason=reason)
    learning = record_engagement_feedback(
        store,
        engagement=before,
        decision="rejected",
        reason=reason,
    )
    return {"engagement": updated, "learning": learning}
