"""WhatsApp Cloud API webhook receptionist & per-company/project IT lead triage."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from .matcher import call_openrouter_chat, load_hermes_env_var
from .publisher import TransportFn, send_whatsapp_cloud_reply
from .quality_guard import humanize_text
from .store import ComplianceViolationError, HubStore


def classify_it_lead(text: str) -> str:
    low = (text or "").lower()
    if any(k in low for k in ("ai", "agent", "chatbot", "llm", "automation", "workflow")):
        return "AI/Automation"
    if any(k in low for k in ("seo", "ranking", "marketing", "linkedin", "ads", "traffic", "gsc")):
        return "SEO/Marketing"
    if any(k in low for k in ("website", "app", "mobile", "react", "erp", "crm", "software", "build", "quote", "price")):
        return "Web/App Dev"
    if any(k in low for k in ("error", "bug", "issue", "down", "help", "support", "not working")):
        return "Support"
    return "General"


def _match_project_for_message(projects: List[dict], text: str) -> Optional[dict]:
    msg_tokens = set(re.findall(r"[a-z0-9]{3,}", (text or "").lower()))
    if not msg_tokens or not projects:
        return projects[0] if len(projects) == 1 else None
    best = None
    best_hits = 0
    for proj in projects:
        ptok = set(
            re.findall(
                r"[a-z0-9]{3,}",
                f"{proj.get('title', '')} {proj.get('summary', '')} {proj.get('keywords', '')} {proj.get('tech_stack', '')}".lower(),
            )
        )
        hits = len(msg_tokens & ptok)
        if hits > best_hits:
            best_hits = hits
            best = proj
    return best


def _draft_whatsapp_reply(
    *,
    store: HubStore,
    company: dict,
    project: Optional[dict],
    customer_name: str,
    message_text: str,
    lead_category: str,
    hermes_home: Path,
    use_llm: bool,
) -> str:
    products = store.list_products(company["id"])
    learnings = store.list_learnings(company["id"], limit=5, project_id=project["id"] if project else None)
    greeting = f"Hi {customer_name}," if customer_name else "Hi there,"

    if use_llm:
        proj_info = f"Matched Project: {project['title']} ({project.get('summary', '')})" if project else "General company inquiry"
        prod_info = ", ".join(p["name"] for p in products[:4]) or company.get("tagline", "")
        lessons = "\n".join(f"- {l['lesson']}" for l in learnings[:4]) or "- None"
        out = call_openrouter_chat(
            hermes_home=hermes_home,
            system_prompt=(
                f"You are the helpful WhatsApp receptionist ONLY for '{company['name']}'.\n"
                f"Voice: {company.get('brand_voice', 'warm, concise, practical')}\n"
                f"Services/Products: {prod_info}\n{proj_info}\nLessons:\n{lessons}\n"
                f"Keep replies short (2-4 sentences), polite, mobile-friendly, and ask one clear clarifying question."
            ),
            user_prompt=f"Category: {lead_category}\nCustomer ({customer_name or 'Visitor'}): {message_text}",
            max_tokens=220,
        )
        if out:
            return humanize_text(out)[:1000]

    focus = project["title"] if project else (products[0]["name"] if products else company["name"])
    return humanize_text(
        f"{greeting} thanks for contacting {company['name']} regarding {lead_category}. "
        f"We handle {focus} and would love to help — could you share a quick note on your timeline or key requirement?"
    )


def verify_whatsapp_webhook(mode: str, verify_token: str, challenge: str, hermes_home: Path) -> str:
    expected = load_hermes_env_var(hermes_home, "WHATSAPP_WEBHOOK_VERIFY_TOKEN")
    if not expected:
        raise ValueError("WHATSAPP_WEBHOOK_VERIFY_TOKEN is not configured in .env")
    if mode == "subscribe" and verify_token == expected:
        return challenge
    raise PermissionError("WhatsApp webhook verification token mismatch")


def _extract_events(payload: Dict[str, Any]) -> List[Dict[str, str]]:
    if "message_text" in payload and "from_phone" in payload:
        return [
            {
                "phone_number_id": str(payload.get("phone_number_id") or ""),
                "company_id": str(payload.get("company_id") or ""),
                "project_id": str(payload.get("project_id") or ""),
                "from_phone": str(payload["from_phone"]),
                "customer_name": str(payload.get("customer_name") or ""),
                "message_text": str(payload["message_text"]),
                "external_msg_id": str(payload.get("external_msg_id") or ""),
            }
        ]
    events: List[Dict[str, str]] = []
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            val = change.get("value") or {}
            pnid = str((val.get("metadata") or {}).get("phone_number_id") or "")
            contacts = {c.get("wa_id"): (c.get("profile") or {}).get("name", "") for c in (val.get("contacts") or [])}
            for msg in val.get("messages") or []:
                if msg.get("type") != "text":
                    continue
                sender = str(msg.get("from") or "")
                body = str((msg.get("text") or {}).get("body") or "").strip()
                if sender and body:
                    events.append({
                        "phone_number_id": pnid,
                        "company_id": "",
                        "project_id": "",
                        "from_phone": sender,
                        "customer_name": contacts.get(sender, ""),
                        "message_text": body,
                        "external_msg_id": str(msg.get("id") or ""),
                    })
    return events


def handle_inbound_webhook(
    store: HubStore,
    payload: Dict[str, Any],
    *,
    hermes_home: Path = Path(r"D:\hermesagent\data"),
    use_llm: bool = True,
    transport: Optional[TransportFn] = None,
) -> Dict[str, Any]:
    """Route inbound WhatsApp messages strictly to the owning company/project account."""
    events = _extract_events(payload)
    all_wa_accounts = [a for a in store.list_accounts() if a["platform"] == "whatsapp" and a.get("status") == "connected"]
    processed: List[dict] = []

    for ev in events:
        acct = None
        if ev["phone_number_id"]:
            for a in all_wa_accounts:
                if (a.get("target_identifier") or "").strip() == ev["phone_number_id"]:
                    acct = a
                    break
        if not acct and ev["company_id"]:
            acct = store.resolve_company_account(
                ev["company_id"],
                "whatsapp",
                project_id=int(ev["project_id"]) if ev["project_id"] else None,
            )

        company_id = acct["company_id"] if acct else ev["company_id"]
        if not company_id:
            raise ValueError(f"No WhatsApp company account matched phone_number_id '{ev['phone_number_id']}'")
        company = store.get_company(company_id)
        if not company:
            raise ValueError(f"Unknown company '{company_id}'")

        projects = store.list_projects(company_id)
        if ev["project_id"]:
            proj = store.get_project(int(ev["project_id"]))
        elif acct and acct.get("project_id"):
            proj = store.get_project(int(acct["project_id"]))
        else:
            proj = _match_project_for_message(projects, ev["message_text"])

        lead_cat = classify_it_lead(ev["message_text"])
        draft = _draft_whatsapp_reply(
            store=store,
            company=company,
            project=proj,
            customer_name=ev["customer_name"],
            message_text=ev["message_text"],
            lead_category=lead_cat,
            hermes_home=hermes_home,
            use_llm=use_llm,
        )

        record = store.add_whatsapp_message(
            company_id=company_id,
            project_id=int(proj["id"]) if proj else None,
            account_id=int(acct["id"]) if acct else None,
            phone_number_id=ev["phone_number_id"] or (acct.get("target_identifier", "") if acct else ""),
            from_phone=ev["from_phone"],
            customer_name=ev["customer_name"],
            message_text=ev["message_text"],
            lead_category=lead_cat,
            lead_summary=f"{lead_cat}: {ev['message_text'][:120]}",
            draft_reply=draft,
            status="pending",
            external_msg_id=ev["external_msg_id"],
        )

        if acct and acct.get("auto_reply") and acct.get("auth_mode") == "official_api":
            try:
                send_whatsapp_cloud_reply(
                    store,
                    company_id=company_id,
                    account_id=int(acct["id"]),
                    to_phone=ev["from_phone"],
                    message_text=draft,
                    hermes_home=hermes_home,
                    transport=transport,
                )
                record = store.update_whatsapp_message(record["id"], status="replied", final_reply=draft)
            except Exception:
                # Keep pending in inbox if Cloud API dispatch fails
                pass
        processed.append(record)

    return {"processed": len(processed), "messages": processed}


def approve_and_send_whatsapp(
    store: HubStore,
    *,
    msg_id: int,
    hermes_home: Path = Path(r"D:\hermesagent\data"),
    edited_reply: Optional[str] = None,
    send_api: bool = True,
    transport: Optional[TransportFn] = None,
) -> dict:
    row = store.get_whatsapp_message(msg_id)
    if not row:
        raise ValueError(f"WhatsApp message #{msg_id} not found")
    reply_text = (edited_reply if edited_reply is not None else (row["final_reply"] or row["draft_reply"])).strip()
    if not reply_text:
        raise ValueError("Reply text cannot be empty")
    if send_api and row.get("account_id"):
        acct = store.resolve_company_account(row["company_id"], "whatsapp", int(row["account_id"]))
        if acct and acct["auth_mode"] == "official_api":
            send_whatsapp_cloud_reply(
                store,
                company_id=row["company_id"],
                account_id=int(row["account_id"]),
                to_phone=row["from_phone"],
                message_text=reply_text,
                hermes_home=hermes_home,
                transport=transport,
            )
            return store.update_whatsapp_message(msg_id, status="replied", final_reply=reply_text)
        raise ComplianceViolationError("WhatsApp account is not configured for official_api Cloud dispatch.")
    return store.update_whatsapp_message(msg_id, status="approved", final_reply=reply_text)
