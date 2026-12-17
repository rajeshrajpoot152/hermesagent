"""Ban-safe Official API publishers with strict per-company token & rate-limit guards."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from .matcher import load_hermes_env_var
from .platforms import get_platform
from .store import ComplianceViolationError, HubStore

TransportFn = Callable[[str, Dict[str, str], Dict[str, Any]], Dict[str, Any]]


def _default_http_post(url: str, headers: Dict[str, str], payload: Dict[str, Any]) -> Dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Platform API HTTP {exc.code}: {detail[:300]}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Platform API network error: {exc}") from exc


def _resolve_account_token(account: dict, hermes_home: Path) -> str:
    env_var = (account.get("credential_env_var") or "").strip()
    if not env_var:
        raise ComplianceViolationError(
            f"Account '{account['account_handle']}' has no credential_env_var configured."
        )
    token = load_hermes_env_var(hermes_home, env_var)
    if not token:
        raise ComplianceViolationError(
            f"Credential env var '{env_var}' is not set in environment or {hermes_home / '.env'}."
        )
    return token


def _publish_dev_to(post: dict, account: dict, token: str, transport: TransportFn) -> Dict[str, Any]:
    tags = [t.strip().lstrip("#")[:20] for t in (post.get("hashtags") or "").split(",") if t.strip()][:4]
    resp = transport(
        "https://dev.to/api/articles",
        {"api-key": token, "User-Agent": "HermesCommunityHub/1.0"},
        {
            "article": {
                "title": post["title"][:128],
                "body_markdown": post["body"],
                "published": True,
                "tags": tags or ["tech", "software"],
            }
        },
    )
    return {"external_post_id": str(resp.get("id", "")), "external_url": str(resp.get("url", ""))}


def _publish_facebook_page(post: dict, account: dict, token: str, transport: TransportFn) -> Dict[str, Any]:
    page_id = (account.get("target_identifier") or "").strip()
    if not page_id:
        raise ComplianceViolationError("Facebook Page account requires target_identifier (Facebook Page ID).")
    message = f"{post['title']}\n\n{post['body']}".strip()
    resp = transport(
        f"https://graph.facebook.com/v21.0/{page_id}/feed",
        {"Authorization": f"Bearer {token}"},
        {"message": message},
    )
    return {"external_post_id": str(resp.get("id", "")), "external_url": ""}


def _publish_linkedin_company(post: dict, account: dict, token: str, transport: TransportFn) -> Dict[str, Any]:
    org_urn = (account.get("target_identifier") or "").strip()
    if not org_urn:
        raise ComplianceViolationError("LinkedIn Company Page requires target_identifier (e.g. urn:li:organization:12345).")
    if not org_urn.startswith("urn:li:"):
        org_urn = f"urn:li:organization:{org_urn}"
    commentary = f"{post['title']}\n\n{post['body']}".strip()
    if post.get("hashtags"):
        tags = " ".join(f"#{t.strip().lstrip('#')}" for t in post["hashtags"].split(",") if t.strip())
        if tags:
            commentary = f"{commentary}\n\n{tags}"
    resp = transport(
        "https://api.linkedin.com/rest/posts",
        {
            "Authorization": f"Bearer {token}",
            "X-Restli-Protocol-Version": "2.0.0",
            "LinkedIn-Version": "202405",
        },
        {
            "author": org_urn,
            "commentary": commentary[:2900],
            "visibility": "PUBLIC",
            "distribution": {"feedDistribution": "MAIN_FEED"},
            "lifecycleState": "PUBLISHED",
        },
    )
    return {"external_post_id": str(resp.get("id", "")), "external_url": ""}


def _publish_pinterest(post: dict, account: dict, token: str, transport: TransportFn) -> Dict[str, Any]:
    board_id = (account.get("target_identifier") or "").strip()
    if not board_id:
        raise ComplianceViolationError("Pinterest account requires target_identifier (Board ID).")
    body_payload: Dict[str, Any] = {
        "board_id": board_id,
        "title": post["title"][:100],
        "description": post["body"][:500],
    }
    media_url = (post.get("media_url") or "").strip()
    if media_url.startswith("http"):
        body_payload["media_source"] = {"source_type": "image_url", "url": media_url}
    resp = transport(
        "https://api.pinterest.com/v5/pins",
        {"Authorization": f"Bearer {token}"},
        body_payload,
    )
    return {"external_post_id": str(resp.get("id", "")), "external_url": str(resp.get("link", ""))}


_PUBLISHERS = {
    "dev_to": _publish_dev_to,
    "facebook_page": _publish_facebook_page,
    "linkedin": _publish_linkedin_company,
    "pinterest": _publish_pinterest,
}


def publish_daily_post(
    store: HubStore,
    *,
    post_id: int,
    hermes_home: Path = Path(r"D:\hermesagent\data"),
    transport: Optional[TransportFn] = None,
) -> dict:
    """Publish a daily post strictly via compliant Official APIs for its owning company."""
    post = store.get_daily_post(post_id)
    if not post:
        raise ValueError(f"Daily post #{post_id} not found")
    spec = get_platform(post["platform"])
    if not post.get("account_id"):
        raise ComplianceViolationError(f"No company account linked to post #{post_id}; cannot auto-publish.")
    account = store.resolve_company_account(
        post["company_id"], spec.id, post["account_id"], project_id=post.get("project_id")
    )
    assert account is not None
    if account["auth_mode"] != "official_api" or not spec.supports_official_api:
        raise ComplianceViolationError(
            f"Auto-publish blocked on {spec.name} ({account['auth_mode']}). Copy draft and publish manually."
        )
    publisher_fn = _PUBLISHERS.get(spec.id)
    if not publisher_fn:
        raise ComplianceViolationError(
            f"Official auto-publish adapter is not enabled for '{spec.id}'; keep in manual review."
        )

    cap = int(account.get("daily_post_cap") or spec.default_daily_post_cap)
    published_today = store.count_daily_posts_for_date(
        post["company_id"], spec.id, post["scheduled_date"], statuses=("published",)
    )
    if published_today >= cap:
        raise ComplianceViolationError(
            f"Anti-ban rate limit: {post['company_id']} already published {published_today}/{cap} on {spec.id} today."
        )

    token = _resolve_account_token(account, Path(hermes_home))
    send = transport or _default_http_post
    meta = publisher_fn(post, account, token, send)
    return store.approve_daily_post(
        post_id,
        mark_published=True,
        external_post_id=meta.get("external_post_id", ""),
        external_url=meta.get("external_url", ""),
    )


def send_whatsapp_cloud_reply(
    store: HubStore,
    *,
    company_id: str,
    account_id: int,
    to_phone: str,
    message_text: str,
    hermes_home: Path = Path(r"D:\hermesagent\data"),
    transport: Optional[TransportFn] = None,
) -> Dict[str, Any]:
    """Send an authorized WhatsApp reply strictly through that company's Official Cloud API credentials."""
    account = store.resolve_company_account(company_id, "whatsapp", account_id)
    assert account is not None
    if account["auth_mode"] != "official_api":
        raise ComplianceViolationError("WhatsApp account is in manual_assist mode; enable official_api with Cloud token.")
    phone_number_id = (account.get("target_identifier") or "").strip()
    if not phone_number_id:
        raise ComplianceViolationError("WhatsApp account requires target_identifier (Meta Phone Number ID).")
    token = _resolve_account_token(account, Path(hermes_home))
    send = transport or _default_http_post
    return send(
        f"https://graph.facebook.com/v21.0/{phone_number_id}/messages",
        {"Authorization": f"Bearer {token}"},
        {
            "messaging_product": "whatsapp",
            "to": to_phone.strip(),
            "type": "text",
            "text": {"body": message_text.strip()[:4096]},
        },
    )
