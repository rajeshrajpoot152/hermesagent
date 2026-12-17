"""Central HTTP API and Web Dashboard server for Multi-Company Community Agent Hub."""

from __future__ import annotations

import argparse
import json
import os
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse

from .api_actions import (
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
from .whatsapp_hub import verify_whatsapp_webhook
from .matcher import analyze_and_draft
from .platforms import list_platforms
from .seed import seed_if_empty
from .self_improve import record_engagement_feedback, teach_company_agent
from .store import ComplianceViolationError, CrossCompanyViolationError, HubStore

STATIC_DIR = Path(__file__).resolve().parent / "static"


class HubApplication:
    def __init__(self, root_dir: Path, hermes_home: Path) -> None:
        self.root_dir = Path(root_dir)
        self.hermes_home = Path(hermes_home)
        self.store = HubStore(self.root_dir)
        seed_if_empty(self.store)


def _json_response(handler: BaseHTTPRequestHandler, status: int, payload: Any) -> None:
    body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(body)


def _read_json_body(handler: BaseHTTPRequestHandler) -> Dict[str, Any]:
    length = int(handler.headers.get("Content-Length", "0") or 0)
    if length <= 0:
        return {}
    raw = handler.rfile.read(length)
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("JSON body must be an object")
    return data


def make_handler(app: HubApplication):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            if path in ("/", "/index.html"):
                html_path = STATIC_DIR / "index.html"
                content = html_path.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return

            try:
                if path == "/api/health":
                    _json_response(self, HTTPStatus.OK, {"ok": True, "root_dir": str(app.root_dir)})
                elif path == "/api/platforms":
                    _json_response(self, HTTPStatus.OK, {"platforms": list_platforms()})
                elif path == "/api/overview":
                    _json_response(self, HTTPStatus.OK, app.store.get_overview())
                elif path == "/api/companies":
                    companies = app.store.list_companies()
                    for c in companies:
                        c["products"] = app.store.list_products(c["id"])
                        c["accounts"] = app.store.list_accounts(c["id"])
                        c["communities"] = app.store.list_communities(c["id"])
                        c["learnings"] = app.store.list_learnings(c["id"], limit=20)
                    _json_response(self, HTTPStatus.OK, {"companies": companies})
                elif path == "/api/accounts":
                    cid = qs.get("company_id", [None])[0]
                    pid_raw = qs.get("project_id", [None])[0]
                    _json_response(self, HTTPStatus.OK, {"accounts": app.store.list_accounts(cid, project_id=int(pid_raw) if pid_raw else None)})
                elif path == "/api/projects":
                    cid = qs.get("company_id", [None])[0]
                    _json_response(self, HTTPStatus.OK, {"projects": app.store.list_projects(cid)})
                elif path == "/api/communities":
                    cid = qs.get("company_id", [None])[0]
                    _json_response(self, HTTPStatus.OK, {"communities": app.store.list_communities(cid)})
                elif path == "/api/engagements":
                    cid = qs.get("company_id", [None])[0]
                    plat = qs.get("platform", [None])[0]
                    status = qs.get("status", [None])[0]
                    rows = app.store.list_engagements(company_id=cid, platform=plat, status=status)
                    _json_response(self, HTTPStatus.OK, {"engagements": rows})
                elif path == "/api/posts":
                    cid = qs.get("company_id", [None])[0]
                    pid_raw = qs.get("project_id", [None])[0]
                    plat = qs.get("platform", [None])[0]
                    status = qs.get("status", [None])[0]
                    sdate = qs.get("scheduled_date", [None])[0]
                    rows = app.store.list_daily_posts(
                        company_id=cid,
                        project_id=int(pid_raw) if pid_raw else None,
                        platform=plat,
                        status=status,
                        scheduled_date=sdate,
                    )
                    _json_response(self, HTTPStatus.OK, {"posts": rows})
                elif path == "/api/health/accounts":
                    _json_response(self, HTTPStatus.OK, get_system_health(app.store, app.hermes_home))
                elif path == "/api/runs":
                    _json_response(self, HTTPStatus.OK, {"runs": app.store.list_runs()})
                elif path == "/api/whatsapp/inbox":
                    cid = qs.get("company_id", [None])[0]
                    pid_raw = qs.get("project_id", [None])[0]
                    status = qs.get("status", [None])[0]
                    rows = app.store.list_whatsapp_messages(
                        company_id=cid,
                        project_id=int(pid_raw) if pid_raw else None,
                        status=status,
                    )
                    _json_response(self, HTTPStatus.OK, {"messages": rows})
                elif path == "/api/webhooks/whatsapp":
                    challenge = verify_whatsapp_webhook(
                        qs.get("hub.mode", [""])[0],
                        qs.get("hub.verify_token", [""])[0],
                        qs.get("hub.challenge", [""])[0],
                        app.hermes_home,
                    )
                    raw = challenge.encode("utf-8")
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                else:
                    m_know = re.fullmatch(r"/api/companies/([^/]+)/knowledge", path)
                    if m_know:
                        pid_raw = qs.get("project_id", [None])[0]
                        _json_response(
                            self,
                            HTTPStatus.OK,
                            get_company_knowledge(app.store, m_know.group(1), project_id=int(pid_raw) if pid_raw else None),
                        )
                    else:
                        _json_response(self, HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})
            except Exception as exc:
                _json_response(self, HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path

            try:
                body = _read_json_body(self)

                if path == "/api/companies":
                    company = app.store.create_company(
                        name=body["name"],
                        company_id=body.get("company_id"),
                        website=body.get("website", ""),
                        tagline=body.get("tagline", ""),
                        profile_summary=body.get("profile_summary", ""),
                        brand_voice=body.get("brand_voice", "helpful, honest, practical"),
                        policies=body.get("policies", ""),
                        pricing_summary=body.get("pricing_summary", ""),
                    )
                    _json_response(self, HTTPStatus.CREATED, {"company": company})
                    return

                m_status = re.fullmatch(r"/api/companies/([^/]+)/status", path)
                if m_status:
                    cid = m_status.group(1)
                    company = app.store.toggle_agent_status(cid, body["status"])
                    _json_response(self, HTTPStatus.OK, {"company": company})
                    return

                m_prod = re.fullmatch(r"/api/companies/([^/]+)/products", path)
                if m_prod:
                    cid = m_prod.group(1)
                    prod = app.store.add_product(
                        company_id=cid,
                        name=body["name"],
                        category=body.get("category", "product"),
                        url=body.get("url", ""),
                        description=body.get("description", ""),
                        features=body.get("features", ""),
                        keywords=body.get("keywords", ""),
                        faqs=body.get("faqs", ""),
                    )
                    _json_response(self, HTTPStatus.CREATED, {"product": prod})
                    return

                m_teach = re.fullmatch(r"/api/companies/([^/]+)/teach", path)
                if m_teach:
                    cid = m_teach.group(1)
                    event = teach_company_agent(
                        app.store,
                        company_id=cid,
                        teaching=body["teaching"],
                        category=body.get("category", "user_teaching"),
                    )
                    _json_response(self, HTTPStatus.CREATED, {"learning": event})
                    return

                if path == "/api/accounts":
                    pid_val = body.get("project_id")
                    acct = app.store.add_account(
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
                    _json_response(self, HTTPStatus.CREATED, {"account": acct})
                    return

                if path == "/api/bulk-import":
                    _json_response(self, HTTPStatus.OK, handle_bulk_import(app.store, body))
                    return

                if path == "/api/inbox/sync":
                    _json_response(self, HTTPStatus.OK, handle_inbox_sync(app.store, body))
                    return

                if path == "/api/one-click/run-all":
                    _json_response(self, HTTPStatus.OK, run_one_click_all(app.store, app.hermes_home, body))
                    return

                if path == "/api/one-click/publish-safe":
                    _json_response(self, HTTPStatus.OK, run_one_click_publish_safe(app.store, app.hermes_home, body))
                    return

                if path == "/api/one-click/send-whatsapp":
                    _json_response(self, HTTPStatus.OK, run_one_click_send_whatsapp(app.store, app.hermes_home, body))
                    return

                if path == "/api/webhooks/whatsapp":
                    _json_response(self, HTTPStatus.OK, handle_whatsapp_inbound(app.store, app.hermes_home, body))
                    return

                m_wa_app = re.fullmatch(r"/api/whatsapp/(\d+)/approve", path)
                if m_wa_app:
                    _json_response(self, HTTPStatus.OK, approve_whatsapp_item(app.store, app.hermes_home, int(m_wa_app.group(1)), body))
                    return

                m_wa_ign = re.fullmatch(r"/api/whatsapp/(\d+)/ignore", path)
                if m_wa_ign:
                    _json_response(self, HTTPStatus.OK, {"message": app.store.update_whatsapp_message(int(m_wa_ign.group(1)), status="ignored")})
                    return

                if path == "/api/companies/clear-samples":
                    removed = app.store.clear_sample_companies()
                    _json_response(self, HTTPStatus.OK, {"removed": removed})
                    return

                m_imp = re.fullmatch(r"/api/companies/([^/]+)/import/(gsc|bing|projects|old-posts)", path)
                if m_imp:
                    res = import_company_data(app.store, m_imp.group(1), m_imp.group(2), body)
                    _json_response(self, HTTPStatus.OK, res)
                    return

                m_web = re.fullmatch(r"/api/companies/([^/]+)/sync-website", path)
                if m_web:
                    _json_response(self, HTTPStatus.OK, sync_company_website(app.store, m_web.group(1), body))
                    return

                if path == "/api/analyze-daily":
                    _json_response(self, HTTPStatus.OK, run_daily_generation(app.store, app.hermes_home, body))
                    return

                m_post_app = re.fullmatch(r"/api/posts/(\d+)/approve", path)
                if m_post_app:
                    res = approve_or_publish_post(app.store, app.hermes_home, int(m_post_app.group(1)), body)
                    _json_response(self, HTTPStatus.OK, res)
                    return

                m_post_rej = re.fullmatch(r"/api/posts/(\d+)/reject", path)
                if m_post_rej:
                    post = app.store.reject_daily_post(int(m_post_rej.group(1)), reason=body.get("reason", ""))
                    _json_response(self, HTTPStatus.OK, {"post": post})
                    return

                if path == "/api/communities":
                    comm = app.store.add_community(
                        company_id=body["company_id"],
                        platform=body["platform"],
                        name=body["name"],
                        url=body.get("url", ""),
                        joined_status=body.get("joined_status", "authorized"),
                        rules_notes=body.get("rules_notes", ""),
                    )
                    _json_response(self, HTTPStatus.CREATED, {"community": comm})
                    return

                if path == "/api/analyze":
                    res = analyze_and_draft(
                        app.store,
                        platform=body["platform"],
                        community_name=body.get("community_name", ""),
                        thread_title=body["thread_title"],
                        inbound_message=body["inbound_message"],
                        thread_url=body.get("thread_url", ""),
                        author_name=body.get("author_name", ""),
                        company_id=body.get("company_id") or None,
                        hermes_home=app.hermes_home,
                        use_llm=bool(body.get("use_llm", True)),
                    )
                    _json_response(self, HTTPStatus.OK, res)
                    return

                m_app = re.fullmatch(r"/api/engagements/(\d+)/approve", path)
                if m_app:
                    eid = int(m_app.group(1))
                    before = app.store.get_engagement(eid)
                    if not before:
                        _json_response(self, HTTPStatus.NOT_FOUND, {"error": f"Engagement #{eid} not found"})
                        return
                    edited = body.get("edited_reply")
                    updated = app.store.approve_engagement(
                        eid,
                        edited_reply=edited,
                        mark_sent=bool(body.get("mark_sent", False)),
                    )
                    learning = record_engagement_feedback(
                        app.store,
                        engagement=before,
                        decision="approved",
                        edited_reply=edited,
                    )
                    _json_response(self, HTTPStatus.OK, {"engagement": updated, "learning": learning})
                    return

                m_rej = re.fullmatch(r"/api/engagements/(\d+)/reject", path)
                if m_rej:
                    eid = int(m_rej.group(1))
                    before = app.store.get_engagement(eid)
                    if not before:
                        _json_response(self, HTTPStatus.NOT_FOUND, {"error": f"Engagement #{eid} not found"})
                        return
                    reason = body.get("reason", "")
                    updated = app.store.reject_engagement(eid, reason=reason)
                    learning = record_engagement_feedback(
                        app.store,
                        engagement=before,
                        decision="rejected",
                        reason=reason,
                    )
                    _json_response(self, HTTPStatus.OK, {"engagement": updated, "learning": learning})
                    return

                _json_response(self, HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})
            except (CrossCompanyViolationError, ComplianceViolationError) as exc:
                _json_response(self, HTTPStatus.FORBIDDEN, {"error": str(exc)})
            except (KeyError, ValueError) as exc:
                _json_response(self, HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except Exception as exc:
                _json_response(self, HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

        def do_DELETE(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            m_del = re.fullmatch(r"/api/companies/([^/]+)", parsed.path)
            if not m_del:
                _json_response(self, HTTPStatus.NOT_FOUND, {"error": "Unknown delete endpoint"})
                return
            cid = m_del.group(1)
            app.store.delete_company(cid)
            _json_response(self, HTTPStatus.OK, {"deleted": cid})

    return Handler


def _resolve_default_hermes_home() -> Path:
    env_home = os.environ.get("HERMES_HOME", "").strip()
    if env_home:
        return Path(env_home)
    candidate = Path(__file__).resolve().parents[3] / "data"
    if candidate.is_dir():
        return candidate
    return Path(r"D:\hermesagent\data")


def create_server(
    host: str = "127.0.0.1",
    port: int = 8787,
    root_dir: Optional[Path] = None,
    hermes_home: Optional[Path] = None,
) -> ThreadingHTTPServer:
    resolved_root = Path(root_dir or Path(__file__).resolve().parent.parent)
    resolved_home = Path(hermes_home or _resolve_default_hermes_home())
    app = HubApplication(resolved_root, resolved_home)
    return ThreadingHTTPServer((host, port), make_handler(app))


def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-Company Community Engagement Hub Dashboard")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--hermes-home", default=str(_resolve_default_hermes_home()))
    args = parser.parse_args()

    srv = create_server(args.host, args.port, Path(args.root), Path(args.hermes_home))
    print(f"Community Agent Hub running at http://{args.host}:{args.port}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
