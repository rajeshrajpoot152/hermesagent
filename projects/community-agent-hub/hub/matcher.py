"""Smart Company & Product Matching Engine with optional OpenRouter LLM drafting."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .platforms import get_platform
from .store import HubStore

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "do", "for",
    "from", "have", "how", "i", "if", "in", "is", "it", "me", "my", "no", "not",
    "of", "on", "or", "our", "so", "that", "the", "their", "this", "to", "us",
    "we", "what", "when", "where", "which", "who", "why", "with", "you", "your",
    "hai", "ka", "ke", "ki", "ko", "kya", "me", "mein", "se", "aur", "par",
}

HELP_INTENT_HINTS = {
    "?", "help", "recommend", "suggestion", "suggest", "looking for", "need",
    "best tool", "alternative", "how to", "how do", "anyone know", "problem",
    "issue", "error", "solve", "fix", "compare", "vs", "kaise", "chahiye",
}


def _tokenize(text: str) -> List[str]:
    words = re.findall(r"[a-z0-9][a-z0-9.+-]{1,}", (text or "").lower())
    return [w for w in words if w not in STOPWORDS]


def _detect_intent(title: str, body: str) -> str:
    combined = f"{title} {body}".lower()
    if any(h in combined for h in ("recommend", "looking for", "alternative", "best tool", "suggest")):
        return "recommendation_request"
    if any(h in combined for h in ("error", "issue", "problem", "bug", "fix", "stuck", "failing")):
        return "problem_solving"
    if "?" in combined or any(w in combined.split() for w in ("how", "what", "which", "why", "can")):
        return "question"
    return "discussion"


def _score_product(query_tokens: List[str], query_text: str, company: dict, product: dict) -> Tuple[float, List[str]]:
    if not query_tokens:
        return 0.0, []
    qset = set(query_tokens)
    kw_tokens = set(_tokenize(product.get("keywords", "")))
    name_tokens = set(_tokenize(product.get("name", "")))
    desc_tokens = set(_tokenize(
        f"{product.get('description', '')} {product.get('features', '')} {product.get('faqs', '')} "
        f"{company.get('tagline', '')} {company.get('profile_summary', '')}"
    ))

    matched_terms: List[str] = []
    score = 0.0

    # Strongest weight: exact product name or keyword hits
    name_hits = qset & name_tokens
    kw_hits = qset & kw_tokens
    desc_hits = qset & desc_tokens

    for term in sorted(name_hits):
        score += 0.35
        matched_terms.append(term)
    for term in sorted(kw_hits - name_hits):
        score += 0.25
        matched_terms.append(term)
    for term in sorted(desc_hits - name_hits - kw_hits):
        score += 0.08
        matched_terms.append(term)

    # Phrase match bonus on comma-separated keywords
    qlow = query_text.lower()
    for raw_kw in (product.get("keywords") or "").split(","):
        phrase = raw_kw.strip().lower()
        if len(phrase) >= 4 and phrase in qlow:
            score += 0.30
            if phrase not in matched_terms:
                matched_terms.append(phrase)

    return min(score, 1.0), matched_terms[:8]


def load_hermes_env_var(hermes_home: Path, var_name: str) -> str:
    """Read an env var from process environment or HERMES_HOME/.env without leaking across companies."""
    key = (var_name or "").strip()
    if not key:
        return ""
    val = os.environ.get(key, "").strip()
    if val:
        return val
    env_file = Path(hermes_home) / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
            stripped = line.strip()
            if stripped.startswith(f"{key}="):
                return stripped.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def _load_hermes_model_settings(hermes_home: Path) -> Tuple[str, str, str, str]:
    openrouter_key = load_hermes_env_var(hermes_home, "OPENROUTER_API_KEY")
    gemini_key = load_hermes_env_var(hermes_home, "GEMINI_API_KEY") or load_hermes_env_var(hermes_home, "GOOGLE_API_KEY")

    model = "openrouter/free"
    provider = "openrouter"
    cfg_file = Path(hermes_home) / "config.yaml"
    if cfg_file.exists():
        in_model = False
        for line in cfg_file.read_text(encoding="utf-8", errors="replace").splitlines():
            if re.match(r"^model:\s*$", line):
                in_model = True
                continue
            if in_model and re.match(r"^[a-zA-Z0-9_]+:", line):
                break
            if in_model:
                m_def = re.match(r'^\s+default:\s*["\']?([^"\'#]+)["\']?', line)
                if m_def:
                    model = m_def.group(1).strip()
                m_prov = re.match(r'^\s+provider:\s*["\']?([^"\'#]+)["\']?', line)
                if m_prov:
                    provider = m_prov.group(1).strip().lower()
    return openrouter_key, gemini_key, model, provider


def _load_hermes_openrouter_settings(hermes_home: Path) -> Tuple[str, str]:
    or_key, _, model, _ = _load_hermes_model_settings(hermes_home)
    return or_key, model


def _call_gemini_chat(
    *,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 450,
    hermes_home: Optional[Path] = None,
    transport=None,
) -> Optional[str]:
    if not api_key or "..." in api_key:
        return None
    gemini_model = model.split("/", 1)[-1] if "gemini" in model.lower() else "gemini-3.6-flash"
    custom_base = load_hermes_env_var(hermes_home, "GEMINI_BASE_URL") if hermes_home else ""
    bases = (
        [custom_base.rstrip("/")]
        if custom_base
        else [
            "https://generativelanguage.googleapis.com/v1beta",
            "https://aiplatform.googleapis.com/v1beta1/publishers/google",
        ]
    )
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"maxOutputTokens": max_tokens},
    }

    def _post(url: str, headers: Dict[str, str], body: dict) -> dict:
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json", **headers},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=18) as resp:
            return json.loads(resp.read().decode("utf-8"))

    send = transport or _post
    for base in bases:
        url = f"{base}/models/{gemini_model}:generateContent"
        try:
            data = send(url, {"x-goog-api-key": api_key}, payload)
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(str(p.get("text", "")) for p in parts).strip()
            if text:
                return text
        except (urllib.error.URLError, urllib.error.HTTPError, KeyError, IndexError, TimeoutError, ValueError):
            continue
    return None


def _call_openrouter_raw(
    *,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 450,
) -> Optional[str]:
    if not api_key or "..." in api_key:
        return None
    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": max_tokens,
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://hermes-agent.nousresearch.com",
            "X-Title": "Hermes Community Agent Hub",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=18) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"].strip()
            return content or None
    except (urllib.error.URLError, urllib.error.HTTPError, KeyError, IndexError, TimeoutError, ValueError):
        return None


def call_openrouter_chat(
    *,
    hermes_home: Path,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 450,
) -> Optional[str]:
    """Call configured LLM provider (OpenRouter or Gemini) with automatic cross-provider failover."""
    or_key, gem_key, model, provider = _load_hermes_model_settings(hermes_home)
    if provider == "gemini":
        res = _call_gemini_chat(
            api_key=gem_key, model=model, system_prompt=system_prompt,
            user_prompt=user_prompt, max_tokens=max_tokens, hermes_home=hermes_home,
        )
        if res:
            return res
        return _call_openrouter_raw(
            api_key=or_key, model=model, system_prompt=system_prompt,
            user_prompt=user_prompt, max_tokens=max_tokens,
        )

    res = _call_openrouter_raw(
        api_key=or_key, model=model, system_prompt=system_prompt,
        user_prompt=user_prompt, max_tokens=max_tokens,
    )
    if res:
        return res
    return _call_gemini_chat(
        api_key=gem_key, model=model, system_prompt=system_prompt,
        user_prompt=user_prompt, max_tokens=max_tokens, hermes_home=hermes_home,
    )


def _draft_with_openrouter(
    *,
    hermes_home: Path,
    company: dict,
    product: Optional[dict],
    platform_name: str,
    community_name: str,
    thread_title: str,
    inbound_message: str,
    should_share_link: bool,
    learnings: List[dict],
    prior_context: List[dict],
) -> Optional[str]:
    or_key, gem_key, _, _ = _load_hermes_model_settings(hermes_home)
    has_or = bool(or_key and "..." not in or_key)
    has_gem = bool(gem_key and "..." not in gem_key)
    if not (has_or or has_gem):
        return None

    lessons_text = "\n".join(f"- {x['lesson']}" for x in learnings[:6]) or "- None yet"
    history_text = "\n".join(
        f"- [{h['platform']}] {h['thread_title']}: {h.get('final_reply') or h.get('draft_reply', '')[:120]}"
        for h in prior_context[:3]
    ) or "- None"
    product_block = (
        f"Product: {product['name']}\nURL: {product.get('url', '')}\n"
        f"Features: {product.get('features', '')}\nDescription: {product.get('description', '')}"
        if product
        else "No single product matched; use general company expertise only."
    )
    link_instruction = (
        f"You may naturally include this official link if genuinely helpful: {product['url']}"
        if should_share_link and product and product.get("url")
        else "Do NOT include any promotional URL or link in this reply."
    )

    system_prompt = (
        f"You are the official community engagement assistant representing ONLY '{company['name']}'.\n"
        f"Website: {company.get('website', '')}\n"
        f"Brand Voice: {company.get('brand_voice', 'helpful, honest, concise')}\n"
        f"Policies: {company.get('policies', 'No spam, disclose affiliation honestly when recommending.')}\n"
        f"{product_block}\n\n"
        f"Company Lessons Learned:\n{lessons_text}\n\n"
        f"Recent Company Engagement Context:\n{history_text}\n\n"
        f"Rules: Never mention other companies. Be genuinely helpful first, concise, natural for {platform_name}. {link_instruction}"
    )
    user_prompt = (
        f"Platform: {platform_name}\nCommunity: {community_name}\n"
        f"Thread Title: {thread_title}\nMessage: {inbound_message}\n\n"
        f"Write the community reply directly."
    )

    return call_openrouter_chat(
        hermes_home=hermes_home,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        max_tokens=350,
    )


def _draft_deterministic_reply(
    *,
    company: dict,
    product: Optional[dict],
    intent: str,
    should_share_link: bool,
    thread_title: str,
    learnings: List[dict],
) -> str:
    opener = (
        "Good question — here is a practical way to approach this:"
        if intent in ("question", "recommendation_request")
        else "Sharing a quick practical note that might help with this:"
    )
    if product:
        features = product.get("features") or product.get("description") or company.get("profile_summary")
        core = f"For this use case, {product['name']} (from {company['name']}) focuses on {features.rstrip('.')}."
        link_line = (
            f"\n\nIf you want to check it out, here is the official page: {product['url']}"
            if should_share_link and product.get("url")
            else ""
        )
    else:
        core = f"At {company['name']}, we usually recommend starting with a clear workflow checklist before picking tools."
        link_line = ""

    lesson_hint = ""
    if learnings:
        lesson_hint = f"\n\n(Note applied from {company['name']} memory: {learnings[0]['lesson'][:110]})"

    return f"{opener}\n\n{core}{link_line}{lesson_hint}".strip()


def analyze_and_draft(
    store: HubStore,
    *,
    platform: str,
    community_name: str,
    thread_title: str,
    inbound_message: str,
    thread_url: str = "",
    author_name: str = "",
    company_id: Optional[str] = None,
    hermes_home: Path = Path(r"D:\hermesagent\data"),
    use_llm: bool = True,
) -> dict:
    """Match a discussion to the right company & product, enforce isolation, and queue a compliant draft."""
    spec = get_platform(platform)
    query_text = f"{thread_title}\n{inbound_message}\n{community_name}"
    query_tokens = _tokenize(query_text)
    intent = _detect_intent(thread_title, inbound_message)

    companies = [store.get_company(company_id)] if company_id else store.list_companies()
    active_companies = [c for c in companies if c and c.get("agent_status") == "active"]

    best_score = 0.0
    best_company: Optional[dict] = None
    best_product: Optional[dict] = None
    best_terms: List[str] = []

    for comp in active_companies:
        products = store.list_products(comp["id"])
        if not products:
            # Score against company profile directly if no products registered yet
            c_score, c_terms = _score_product(query_tokens, query_text, comp, {
                "name": comp["name"],
                "keywords": comp.get("tagline", ""),
                "description": comp.get("profile_summary", ""),
                "features": "",
                "faqs": "",
            })
            if c_score > best_score:
                best_score = c_score
                best_company = comp
                best_product = None
                best_terms = c_terms
            continue

        for prod in products:
            p_score, p_terms = _score_product(query_tokens, query_text, comp, prod)
            if p_score > best_score:
                best_score = p_score
                best_company = comp
                best_product = prod
                best_terms = p_terms

    # Minimum relevance threshold to avoid off-topic promotion
    if not best_company or best_score < 0.20:
        return {
            "matched": False,
            "reason": "Discussion does not sufficiently match any active company or product. Skipping promotion per compliance policy.",
            "relevance_score": round(best_score, 3),
            "intent": intent,
            "platform": spec.id,
        }

    # Resolve ONLY this matched company's account on this platform
    account = store.resolve_company_account(best_company["id"], spec.id)
    should_share_link = bool(
        best_product
        and best_product.get("url")
        and best_score >= 0.25
        and intent in ("question", "recommendation_request", "problem_solving")
    )
    shared_link = best_product["url"] if (should_share_link and best_product) else ""

    learnings = store.list_learnings(best_company["id"], limit=6)
    prior_context = store.list_engagements(company_id=best_company["id"], platform=spec.id, limit=5)

    draft: Optional[str] = None
    llm_used = False
    if use_llm:
        draft = _draft_with_openrouter(
            hermes_home=hermes_home,
            company=best_company,
            product=best_product,
            platform_name=spec.name,
            community_name=community_name,
            thread_title=thread_title,
            inbound_message=inbound_message,
            should_share_link=should_share_link,
            learnings=learnings,
            prior_context=prior_context,
        )
        llm_used = draft is not None

    if not draft:
        draft = _draft_deterministic_reply(
            company=best_company,
            product=best_product,
            intent=intent,
            should_share_link=should_share_link,
            thread_title=thread_title,
            learnings=learnings,
        )

    compliance_mode = account["auth_mode"] if account else spec.default_mode
    match_reason = (
        f"Intent={intent}; score={best_score:.2f}; matched terms={', '.join(best_terms) or 'company profile'}"
        + ("" if account else " (no account connected for this company/platform yet — queued for manual setup)")
    )

    engagement = store.create_engagement(
        company_id=best_company["id"],
        account_id=account["id"] if account else None,
        platform=spec.id,
        community_name=community_name,
        thread_title=thread_title,
        thread_url=thread_url,
        author_name=author_name,
        inbound_message=inbound_message,
        matched_product_id=best_product["id"] if best_product else None,
        relevance_score=round(best_score, 3),
        match_reason=match_reason,
        should_share_link=should_share_link,
        shared_link=shared_link,
        draft_reply=draft,
        status="pending_approval",
        compliance_mode=compliance_mode,
    )

    return {
        "matched": True,
        "llm_used": llm_used,
        "intent": intent,
        "matched_company": best_company,
        "matched_product": best_product,
        "assigned_account": account,
        "engagement": engagement,
    }
