"""Bulk onboarding & drop-folder inbox auto-sync across companies and isolated projects."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from .data_ingestor import (
    import_old_posts_data,
    import_projects_data,
    import_search_console_data,
)
from .store import HubStore, slugify, utc_now


def bulk_import_bundle(store: HubStore, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Idempotently import multiple companies, their separate projects, products, and accounts in one click."""
    companies_in = payload.get("companies") or []
    if not isinstance(companies_in, list):
        raise ValueError("'companies' must be a list")

    created_companies = 0
    created_projects = 0
    created_products = 0
    created_accounts = 0
    errors: List[dict] = []

    for cdata in companies_in:
        if not isinstance(cdata, dict) or not cdata.get("name"):
            continue
        cid = slugify(cdata.get("company_id") or cdata["name"])
        if not store.get_company(cid):
            store.create_company(
                company_id=cid,
                name=cdata["name"],
                website=cdata.get("website", ""),
                tagline=cdata.get("tagline", ""),
                profile_summary=cdata.get("profile_summary", ""),
                brand_voice=cdata.get("brand_voice", "helpful, honest, concise"),
                policies=cdata.get("policies", "Help first; never spam."),
                pricing_summary=cdata.get("pricing_summary", ""),
            )
            created_companies += 1

        existing_prods = {p["name"].lower(): p for p in store.list_products(cid)}
        for prod in cdata.get("products") or []:
            pname = (prod.get("name") or "").strip()
            if pname and pname.lower() not in existing_prods:
                store.add_product(
                    company_id=cid,
                    name=pname,
                    category=prod.get("category", "product"),
                    url=prod.get("url", ""),
                    description=prod.get("description", ""),
                    features=prod.get("features", ""),
                    keywords=prod.get("keywords", ""),
                    faqs=prod.get("faqs", ""),
                )
                created_products += 1

        existing_projs = {p["title"].lower(): p for p in store.list_projects(cid)}
        proj_id_map: Dict[str, int] = {k: int(v["id"]) for k, v in existing_projs.items()}
        for proj in cdata.get("projects") or []:
            ptitle = (proj.get("title") or "").strip()
            if not ptitle:
                continue
            if ptitle.lower() not in proj_id_map:
                created = store.add_project(
                    company_id=cid,
                    title=ptitle,
                    client_domain=proj.get("client_domain", ""),
                    summary=proj.get("summary", ""),
                    tech_stack=proj.get("tech_stack", ""),
                    outcomes=proj.get("outcomes", ""),
                    project_url=proj.get("project_url", ""),
                    keywords=proj.get("keywords", ""),
                )
                proj_id_map[ptitle.lower()] = int(created["id"])
                created_projects += 1

        existing_accts = {(a["platform"], a["account_handle"].lower()) for a in store.list_accounts(cid)}
        for acct in cdata.get("accounts") or []:
            plat = (acct.get("platform") or "").strip().lower()
            handle = (acct.get("account_handle") or "").strip()
            if not plat or not handle or (plat, handle.lower()) in existing_accts:
                continue
            p_ref = (acct.get("project_title") or "").strip().lower()
            pid = proj_id_map.get(p_ref) if p_ref else acct.get("project_id")
            try:
                store.add_account(
                    company_id=cid,
                    project_id=int(pid) if pid else None,
                    platform=plat,
                    account_handle=handle,
                    display_name=acct.get("display_name", ""),
                    auth_mode=acct.get("auth_mode") or None,
                    credential_env_var=acct.get("credential_env_var", ""),
                    approval_required=bool(acct.get("approval_required", True)),
                    auto_publish=bool(acct.get("auto_publish", False)),
                    auto_reply=bool(acct.get("auto_reply", False)),
                    daily_post_cap=acct.get("daily_post_cap"),
                    target_identifier=acct.get("target_identifier", ""),
                )
                created_accounts += 1
                existing_accts.add((plat, handle.lower()))
            except Exception as exc:
                errors.append({"company_id": cid, "platform": plat, "error": str(exc)})

    return {
        "created_companies": created_companies,
        "created_projects": created_projects,
        "created_products": created_products,
        "created_accounts": created_accounts,
        "errors": errors,
    }


def _ingest_inbox_dir(store: HubStore, company_id: str, inbox_dir: Path, project_id: Optional[int] = None) -> List[dict]:
    if not inbox_dir.is_dir():
        return []
    processed_dir = inbox_dir / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)
    actions: List[dict] = []
    stamp = utc_now().replace(":", "-")

    for fp in sorted(inbox_dir.iterdir()):
        if not fp.is_file():
            continue
        low = fp.name.lower()
        if not (low.endswith(".csv") or low.endswith(".json")):
            continue
        raw = fp.read_text(encoding="utf-8", errors="replace")
        res = None
        if "gsc" in low:
            res = import_search_console_data(store, company_id=company_id, source="gsc", raw_text=raw, project_id=project_id)
        elif "bing" in low:
            res = import_search_console_data(store, company_id=company_id, source="bing", raw_text=raw, project_id=project_id)
        elif "project" in low and project_id is None:
            res = import_projects_data(store, company_id=company_id, raw_text=raw)
        elif "old" in low or "post" in low:
            res = import_old_posts_data(store, company_id=company_id, raw_text=raw, project_id=project_id)

        if res is not None:
            shutil.move(str(fp), str(processed_dir / f"{stamp}_{fp.name}"))
            actions.append({"file": fp.name, "project_id": project_id, **res})
    return actions


def sync_inbox_folders(store: HubStore, *, company_id: Optional[str] = None, project_id: Optional[int] = None) -> dict:
    """Ingest any dropped CSV/JSON files in company and per-project inbox folders."""
    companies = [store.get_company(company_id)] if company_id else store.list_companies()
    ingested: List[dict] = []

    for comp in companies:
        if not comp:
            continue
        cid = comp["id"]
        cdir = store._company_dir(cid)
        if project_id is None:
            ingested.extend(_ingest_inbox_dir(store, cid, cdir / "inbox", project_id=None))
        for proj in store.list_projects(cid):
            if project_id is not None and int(proj["id"]) != int(project_id):
                continue
            pdir = store._project_dir(cid, proj["title"])
            ingested.extend(_ingest_inbox_dir(store, cid, pdir / "inbox", project_id=int(proj["id"])))

    return {"files_processed": len(ingested), "details": ingested}
