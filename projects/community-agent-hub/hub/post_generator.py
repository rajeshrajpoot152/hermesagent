"""Daily platform-native post generator for isolated multi-company marketing."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from .daily_analyzer import analyze_company_opportunities
from .matcher import call_openrouter_chat, load_hermes_env_var
from .platforms import get_platform
from .publisher import publish_daily_post
from .quality_guard import humanize_and_lint_post
from .store import ComplianceViolationError, HubStore

DEFAULT_DAILY_PLATFORMS = [
    "linkedin",
    "pinterest",
    "facebook_page",
    "dev_to",
    "medium",
    "reddit",
    "quora",
    "product_hunt",
]


def today_utc_date() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _build_platform_post_with_llm(
    *,
    hermes_home: Path,
    company: dict,
    platform_id: str,
    opportunity: dict,
    learnings: List[dict],
) -> Optional[dict]:
    spec = get_platform(platform_id)
    project = opportunity.get("project")
    product = opportunity.get("product")
    lessons_block = "\n".join(f"- {l['lesson']}" for l in learnings[:6]) or "- None yet"
    project_block = (
        f"Project Case Study: {project['title']} | Stack: {project.get('tech_stack', '')} | Outcomes: {project.get('outcomes', '')}"
        if project
        else "No specific project attached."
    )
    product_block = (
        f"Service/Product: {product['name']} ({product.get('url', '')}) — {product.get('description', '')}"
        if product
        else f"Website: {company.get('website', '')}"
    )

    system_prompt = (
        f"You are the dedicated marketing & technical writer ONLY for '{company['name']}'.\n"
        f"Brand Voice: {company.get('brand_voice', 'helpful, practical, authentic')}\n"
        f"Policies: {company.get('policies', 'Never spam; provide genuine technical/business value first.')}\n"
        f"{product_block}\n{project_block}\n"
        f"Lessons from past reviews:\n{lessons_block}\n\n"
        f"Platform: {spec.name}\nFormat rule: {spec.post_format_hint}\n"
        f"Writing rules: Sound completely natural and human (avoid AI clichés like 'delve', 'game-changer', 'revolutionize'). "
        f"Return ONLY valid JSON with keys: title, body, hashtags, media_prompt."
    )
    user_prompt = (
        f"Topic: {opportunity['topic']}\n"
        f"Data Insight: {opportunity['source_insight']}\n"
        f"Target URL (use only if natural for {spec.name}): {opportunity.get('landing_url', '')}\n\n"
        f"Generate a single unique {spec.name} post JSON."
    )

    raw = call_openrouter_chat(
        hermes_home=hermes_home,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        max_tokens=650,
    )
    if not raw:
        return None
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict) and parsed.get("body"):
            return {
                "title": str(parsed.get("title") or opportunity["topic"])[:140],
                "body": str(parsed["body"]).strip(),
                "hashtags": str(parsed.get("hashtags") or ""),
                "media_prompt": str(parsed.get("media_prompt") or ""),
            }
    except ValueError:
        return None
    return None


def _build_platform_post_fallback(
    *,
    company: dict,
    platform_id: str,
    opportunity: dict,
) -> dict:
    spec = get_platform(platform_id)
    project = opportunity.get("project")
    product = opportunity.get("product")
    topic = opportunity["topic"]
    url = opportunity.get("landing_url") or company.get("website") or ""
    kw = (opportunity.get("keywords") or "software, engineering").strip()
    tag_list = [w.strip().replace(" ", "") for w in kw.split(",") if w.strip()][:4] or ["Tech", "Software"]
    hashtags = ", ".join(tag_list)

    proj_detail = (
        f"In our recent work on {project['title']}, we used {project.get('tech_stack') or 'a modular architecture'} "
        f"to deliver {project.get('outcomes') or 'measurable reliability improvements'}."
        if project
        else f"At {company['name']}, we focus on practical engineering workflows over hype."
    )
    prod_note = f"Learn more about {product['name']}: {url}" if (product and url) else (f"Details: {url}" if url else "")

    if spec.id == "linkedin":
        title = topic[:120]
        body = (
            f"Most teams struggle with {kw} because they skip the workflow basics.\n\n"
            f"{proj_detail}\n\n"
            f"3 quick takeaways:\n"
            f"1. Start with clear data ownership and measurable KPIs.\n"
            f"2. Automate repetitive checks while keeping human review on edge cases.\n"
            f"3. Measure weekly outcomes instead of vanity metrics.\n\n"
            f"{prod_note}\n\nWhat bottleneck are you seeing right now?"
        ).strip()
    elif spec.id == "dev_to":
        title = topic[:120]
        body = (
            f"## Why {kw} breaks in production\n\n"
            f"{proj_detail}\n\n"
            f"## Practical Checklist\n"
            f"- Isolate state and credentials per tenant/client\n"
            f"- Add rate limits and idempotency checks before scaling\n"
            f"- Log structured outcomes for continuous feedback\n\n"
            f"## Takeaways\n"
            f"Keep architecture simple first, then automate safely. {prod_note}"
        ).strip()
    elif spec.id == "pinterest":
        title = topic[:95]
        body = (
            f"Step-by-step checklist for {kw}. {proj_detail} "
            f"Save this guide for your team's next sprint. {prod_note}"
        ).strip()
    elif spec.id == "quora":
        title = f"How should a business approach {kw}?"
        body = (
            f"The most reliable way to handle {kw} is to map your data flow first, pick tools that match your team's "
            f"daily volume, and avoid over-automating customer-facing steps.\n\n"
            f"{proj_detail}\n\n"
            f"If you start small with clear metrics, you avoid costly rewrites later."
        ).strip()
    elif spec.id == "reddit":
        title = f"Lessons learned working on {kw}"
        body = (
            f"Sharing a few practical notes from building around {kw}:\n\n"
            f"{proj_detail}\n\n"
            f"Biggest lesson: keeping strict boundaries and simple observability saved us hours of debugging. "
            f"Happy to share how we structured it if anyone is working on something similar."
        ).strip()
    elif spec.id == "medium":
        title = topic[:120]
        body = (
            f"### Understanding the real problem behind {kw}\n\n"
            f"{proj_detail}\n\n"
            f"### A sustainable framework\n"
            f"1. Audit existing data and remove duplicate work.\n"
            f"2. Build human-in-the-loop quality gates.\n"
            f"3. Iterate based on real customer feedback.\n\n"
            f"{prod_note}"
        ).strip()
    else:
        title = topic[:120]
        body = f"{proj_detail}\n\nInsight source: {opportunity['source_insight']}.\n{prod_note}".strip()

    media_prompt = (
        f"Clean minimalist tech infographic for '{company['name']}' about {kw}, dark navy & gold palette, readable 3-step diagram."
    )
    return {
        "title": title,
        "body": body,
        "hashtags": hashtags,
        "media_prompt": media_prompt,
    }


def generate_daily_posts_for_company(
    store: HubStore,
    *,
    company_id: str,
    project_id: Optional[int] = None,
    platforms: Optional[List[str]] = None,
    scheduled_date: Optional[str] = None,
    hermes_home: Path = Path(r"D:\hermesagent\data"),
    use_llm: bool = True,
    allow_auto_publish: bool = False,
) -> dict:
    """Analyze a company (or one isolated project) and create non-duplicate platform posts concurrently."""
    company = store.get_company(company_id)
    if not company:
        raise ValueError(f"Unknown company '{company_id}'")
    if company.get("agent_status") != "active":
        return {"company_id": company_id, "project_id": project_id, "skipped": True, "reason": "Company agent is paused", "posts": [], "errors": []}

    date_str = scheduled_date or today_utc_date()
    accounts = store.list_accounts(company_id, project_id=project_id)
    acct_by_platform: Dict[str, dict] = {}
    for a in accounts:
        if a.get("status") != "connected":
            continue
        prev = acct_by_platform.get(a["platform"])
        # Prefer project-bound account over company-wide fallback
        if not prev or (project_id is not None and a.get("project_id") == project_id):
            acct_by_platform[a["platform"]] = a

    target_platforms = platforms or ([a["platform"] for a in acct_by_platform.values()] or list(DEFAULT_DAILY_PLATFORMS))
    seen_p = set()
    ordered_platforms = []
    for p in target_platforms:
        if p not in seen_p and p != "whatsapp":
            seen_p.add(p)
            ordered_platforms.append(p)

    opportunities = analyze_company_opportunities(
        store,
        company_id=company_id,
        project_id=project_id,
        max_topics=max(len(ordered_platforms), 3),
    )
    if not opportunities:
        return {
            "company_id": company_id,
            "project_id": project_id,
            "scheduled_date": date_str,
            "opportunities_analyzed": 0,
            "created_count": 0,
            "posts": [],
            "errors": [{"info": "All candidate topics already exist in old_posts or were rejected."}],
        }
    learnings = store.list_learnings(company_id, limit=10, project_id=project_id)

    def _draft_one(idx_plat):
        idx, plat = idx_plat
        opp = opportunities[idx % len(opportunities)]
        llm_data = (
            _build_platform_post_with_llm(
                hermes_home=hermes_home,
                company=company,
                platform_id=plat,
                opportunity=opp,
                learnings=learnings,
            )
            if use_llm
            else None
        )
        raw_content = llm_data or _build_platform_post_fallback(company=company, platform_id=plat, opportunity=opp)
        linted = humanize_and_lint_post(
            plat,
            raw_content["title"],
            raw_content["body"],
            raw_content.get("hashtags", ""),
        )
        linted["media_prompt"] = raw_content.get("media_prompt", "")
        return plat, opp, linted

    if use_llm and len(ordered_platforms) > 1:
        with ThreadPoolExecutor(max_workers=min(4, len(ordered_platforms))) as pool:
            drafted_items = list(pool.map(_draft_one, enumerate(ordered_platforms)))
    else:
        drafted_items = [_draft_one(pair) for pair in enumerate(ordered_platforms)]

    created_posts: List[dict] = []
    errors: List[dict] = []

    for plat, opp, content in drafted_items:
        acct = acct_by_platform.get(plat)
        proj_tag = f" [p{project_id}]" if project_id is not None else ""
        topic_key = f"{opp['topic']} [{plat}]{proj_tag}"
        try:
            post = store.create_daily_post(
                company_id=company_id,
                project_id=project_id,
                account_id=acct["id"] if acct else None,
                platform=plat,
                scheduled_date=date_str,
                topic=topic_key,
                title=content["title"],
                body=content["body"],
                hashtags=content.get("hashtags", ""),
                media_prompt=content.get("media_prompt", ""),
                source_insight=opp["source_insight"],
                status="draft",
            )
            if (
                allow_auto_publish
                and acct
                and acct.get("auto_publish")
                and acct.get("auth_mode") == "official_api"
                and acct.get("credential_env_var")
                and load_hermes_env_var(hermes_home, acct["credential_env_var"])
            ):
                try:
                    post = publish_daily_post(store, post_id=post["id"], hermes_home=hermes_home)
                except Exception as pub_exc:
                    errors.append({"platform": plat, "post_id": post["id"], "warning": f"Kept as draft: {pub_exc}"})
            created_posts.append(post)
        except ComplianceViolationError as exc:
            errors.append({"platform": plat, "error": str(exc)})

    return {
        "company_id": company_id,
        "project_id": project_id,
        "scheduled_date": date_str,
        "opportunities_analyzed": len(opportunities),
        "created_count": len(created_posts),
        "posts": created_posts,
        "errors": errors,
    }


def generate_daily_posts_all_companies(
    store: HubStore,
    *,
    platforms: Optional[List[str]] = None,
    scheduled_date: Optional[str] = None,
    hermes_home: Path = Path(r"D:\hermesagent\data"),
    use_llm: bool = True,
    allow_auto_publish: bool = False,
    per_project: bool = True,
) -> dict:
    """Run daily analysis & draft generation across every active company (and each separate project when per_project=True)."""
    results = []
    for comp in store.list_companies():
        if comp.get("agent_status") != "active":
            continue
        projects = store.list_projects(comp["id"]) if per_project else []
        if projects:
            for proj in projects:
                results.append(
                    generate_daily_posts_for_company(
                        store,
                        company_id=comp["id"],
                        project_id=int(proj["id"]),
                        platforms=platforms,
                        scheduled_date=scheduled_date,
                        hermes_home=hermes_home,
                        use_llm=use_llm,
                        allow_auto_publish=allow_auto_publish,
                    )
                )
        else:
            results.append(
                generate_daily_posts_for_company(
                    store,
                    company_id=comp["id"],
                    platforms=platforms,
                    scheduled_date=scheduled_date,
                    hermes_home=hermes_home,
                    use_llm=use_llm,
                    allow_auto_publish=allow_auto_publish,
                )
            )
    return {
        "scheduled_date": scheduled_date or today_utc_date(),
        "companies_processed": len({r["company_id"] for r in results}),
        "scopes_processed": len(results),
        "total_created": sum(r.get("created_count", 0) for r in results),
        "results": results,
    }
