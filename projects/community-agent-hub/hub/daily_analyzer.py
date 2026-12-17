"""Daily per-company analyzer: turns GSC, Bing Console, Projects, Website & Old Posts into fresh topics."""

from __future__ import annotations

import re
from typing import Dict, List, Optional

from .store import HubStore


def _tokens(text: str) -> set:
    return set(re.findall(r"[a-z0-9]{3,}", (text or "").lower()))


def _match_best_item(query_text: str, items: List[dict], text_fn) -> Optional[dict]:
    qtok = _tokens(query_text)
    if not qtok or not items:
        return items[0] if items else None
    best = None
    best_overlap = 0
    for item in items:
        itok = _tokens(text_fn(item))
        overlap = len(qtok & itok)
        if overlap > best_overlap:
            best_overlap = overlap
            best = item
    return best or items[0]


def analyze_company_opportunities(
    store: HubStore,
    *,
    company_id: str,
    project_id: Optional[int] = None,
    max_topics: int = 5,
) -> List[dict]:
    """Rank fresh, non-duplicate daily content topics from a company's (or specific project's) isolated data."""
    company = store.get_company(company_id)
    if not company:
        raise ValueError(f"Unknown company '{company_id}'")

    products = store.list_products(company_id)
    if project_id is not None:
        proj = store.get_project(project_id)
        if not proj or proj["company_id"] != company_id:
            raise ValueError(f"Project #{project_id} does not belong to company '{company_id}'")
        projects = [proj]
    else:
        projects = store.list_projects(company_id)
    insights = store.list_search_insights(company_id, limit=120, project_id=project_id)
    website = store.get_website_snapshot(company_id, project_id=project_id) or {}
    learnings = store.list_learnings(company_id, limit=25, project_id=project_id)
    rejected_notes = " ".join(
        l["lesson"].lower() for l in learnings if "reject" in (l.get("event_type") or "")
    )

    candidates: List[Dict] = []

    # 1. Google Search Console & Bing Console high-opportunity queries
    for row in insights:
        query = (row.get("query") or "").strip()
        if not query:
            continue
        impressions = int(row.get("impressions") or 0)
        clicks = int(row.get("clicks") or 0)
        ctr = float(row.get("ctr") or 0.0)
        source_label = (row.get("source") or "gsc").upper()

        # Higher score for high-impression, low-CTR keywords (best organic growth opportunities)
        low_ctr_boost = 1.5 if (impressions >= 50 and ctr < 0.04) else 1.0
        opp_score = round((impressions + clicks * 5 + 10) * low_ctr_boost, 2)

        matched_proj = _match_best_item(
            query, projects, lambda p: f"{p.get('title', '')} {p.get('summary', '')} {p.get('tech_stack', '')} {p.get('keywords', '')}"
        )
        matched_prod = _match_best_item(
            query, products, lambda p: f"{p.get('name', '')} {p.get('keywords', '')} {p.get('description', '')}"
        )
        topic = f"How to solve {query} — practical architecture & lessons"
        if matched_proj:
            topic = f"{query.title()}: lessons from {matched_proj['title']}"

        candidates.append({
            "topic": topic,
            "keywords": query,
            "score": opp_score,
            "source_insight": f"{source_label} query '{query}' ({impressions} impr, {clicks} clicks, {ctr*100:.1f}% CTR)",
            "project": matched_proj,
            "product": matched_prod,
            "landing_url": row.get("page_url") or (matched_prod or {}).get("url") or company.get("website", ""),
        })

    # 2. Company Projects / Case Studies not yet turned into recent posts
    for proj in projects:
        base_kw = proj.get("keywords") or proj.get("tech_stack") or proj["title"]
        matched_prod = _match_best_item(
            f"{proj.get('title', '')} {proj.get('keywords', '')}",
            products,
            lambda p: f"{p.get('name', '')} {p.get('keywords', '')} {p.get('description', '')}",
        )
        proj_url = proj.get("project_url") or (matched_prod or {}).get("url") or company.get("website", "")
        for idx_angle, angle_title in enumerate((
            f"Case study breakdown: {proj['title']}",
            f"Implementation checklist for {proj['title']}",
            f"Common pitfalls solved while building {proj['title']}",
        )):
            candidates.append({
                "topic": angle_title,
                "keywords": base_kw,
                "score": 85.0 - idx_angle * 15.0,
                "source_insight": f"Project case study '{proj['title']}' ({proj.get('tech_stack', 'IT solution')})",
                "project": proj,
                "product": matched_prod,
                "landing_url": proj_url,
            })

    # 3. Products & Website headings fallback so new companies always get daily topics
    for prod in products:
        topic = f"Practical guide: solving workflows with {prod['name']}"
        candidates.append({
            "topic": topic,
            "keywords": prod.get("keywords") or prod["name"],
            "score": 45.0,
            "source_insight": f"Product catalog '{prod['name']}'",
            "project": None,
            "product": prod,
            "landing_url": prod.get("url") or company.get("website", ""),
        })

    for heading in (website.get("headings") or [])[:5]:
        candidates.append({
            "topic": f"Deep dive: {heading} for modern teams",
            "keywords": heading,
            "score": 30.0,
            "source_insight": f"Website heading '{heading}' ({website.get('url', '')})",
            "project": None,
            "product": products[0] if products else None,
            "landing_url": website.get("url") or company.get("website", ""),
        })

    if not candidates:
        candidates.append({
            "topic": f"How {company['name']} approaches reliable IT delivery",
            "keywords": company.get("tagline") or company["name"],
            "score": 10.0,
            "source_insight": f"Company profile '{company['name']}'",
            "project": None,
            "product": None,
            "landing_url": company.get("website", ""),
        })

    # Sort descending and filter out anything already published in old_posts or seen in this batch
    candidates.sort(key=lambda c: c["score"], reverse=True)
    selected: List[dict] = []
    seen_hashes = set()
    for cand in candidates:
        thash = store.compute_topic_hash(cand["topic"])
        if thash in seen_hashes:
            continue
        if store.has_similar_old_post(company_id, cand["topic"], project_id=project_id):
            continue
        # Soft check against rejected lessons
        if cand["keywords"] and cand["keywords"].lower() in rejected_notes:
            continue
        seen_hashes.add(thash)
        selected.append(cand)
        if len(selected) >= max_topics:
            break

    return selected
