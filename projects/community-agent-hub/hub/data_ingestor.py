"""Per-company master data ingestion: GSC, Bing Console, Projects, Old Posts, and Website snapshots."""

from __future__ import annotations

import csv
import io
import json
import re
import urllib.error
import urllib.request
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from .store import HubStore, utc_now


def _parse_number(val: Any, default: float = 0.0) -> float:
    if val is None or val == "":
        return default
    if isinstance(val, (int, float)):
        return float(val)
    text = str(val).strip().replace(",", "")
    is_pct = text.endswith("%")
    if is_pct:
        text = text[:-1].strip()
    try:
        num = float(text)
        return (num / 100.0) if is_pct else num
    except ValueError:
        return default


def _parse_rows_payload(raw_text: Optional[str] = None, rows: Optional[List[dict]] = None) -> List[Dict[str, Any]]:
    if rows is not None:
        return [dict(r) for r in rows if isinstance(r, dict)]
    text = (raw_text or "").strip()
    if not text:
        return []
    if text.startswith("[") or text.startswith("{"):
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            for key in ("rows", "items", "data", "queries", "projects", "posts"):
                if isinstance(parsed.get(key), list):
                    return [dict(r) for r in parsed[key] if isinstance(r, dict)]
            return [parsed]
        if isinstance(parsed, list):
            return [dict(r) for r in parsed if isinstance(r, dict)]
    reader = csv.DictReader(io.StringIO(text))
    return [{(k or "").strip(): (v or "").strip() if isinstance(v, str) else v for k, v in row.items()} for row in reader]


def _pick(row: Dict[str, Any], *keys: str, default: str = "") -> str:
    lower_map = {str(k).strip().lower(): v for k, v in row.items()}
    for k in keys:
        val = lower_map.get(k.lower())
        if val is not None and str(val).strip() != "":
            return str(val).strip()
    return default


def import_search_console_data(
    store: HubStore,
    *,
    company_id: str,
    source: str,
    raw_text: Optional[str] = None,
    rows: Optional[List[dict]] = None,
    project_id: Optional[int] = None,
) -> dict:
    """Import Google Search Console or Bing Webmaster CSV/JSON rows into isolated company storage."""
    parsed = _parse_rows_payload(raw_text=raw_text, rows=rows)
    normalized: List[dict] = []
    for row in parsed:
        query = _pick(row, "query", "top queries", "keyword", "search query")
        page_url = _pick(row, "page_url", "page", "top pages", "url", "landing page")
        if not query and not page_url:
            continue
        impressions = int(_parse_number(_pick(row, "impressions", "impr"), 0))
        clicks = int(_parse_number(_pick(row, "clicks"), 0))
        ctr = _parse_number(_pick(row, "ctr", "avg. ctr"), 0.0)
        if ctr == 0.0 and impressions > 0 and clicks > 0:
            ctr = round(clicks / impressions, 4)
        position = _parse_number(_pick(row, "position", "avg. position", "avg position"), 0.0)
        normalized.append({
            "query": query,
            "page_url": page_url,
            "impressions": impressions,
            "clicks": clicks,
            "ctr": round(ctr, 4),
            "position": round(position, 2),
        })
    count = store.add_search_insights(company_id, source, normalized, project_id=project_id)
    return {"company_id": company_id, "project_id": project_id, "source": source.lower(), "imported": count}


def import_projects_data(
    store: HubStore,
    *,
    company_id: str,
    raw_text: Optional[str] = None,
    rows: Optional[List[dict]] = None,
) -> dict:
    """Import company projects / case studies from CSV or JSON."""
    parsed = _parse_rows_payload(raw_text=raw_text, rows=rows)
    created: List[dict] = []
    for row in parsed:
        title = _pick(row, "title", "name", "project", "project_name")
        if not title:
            continue
        created.append(
            store.add_project(
                company_id=company_id,
                title=title,
                client_domain=_pick(row, "client_domain", "domain", "industry"),
                summary=_pick(row, "summary", "description", "details"),
                tech_stack=_pick(row, "tech_stack", "stack", "technologies"),
                outcomes=_pick(row, "outcomes", "results", "impact"),
                project_url=_pick(row, "project_url", "url", "link"),
                keywords=_pick(row, "keywords", "tags"),
            )
        )
    return {"company_id": company_id, "imported": len(created), "projects": created}


def import_old_posts_data(
    store: HubStore,
    *,
    company_id: str,
    raw_text: Optional[str] = None,
    rows: Optional[List[dict]] = None,
    default_platform: str = "linkedin",
    project_id: Optional[int] = None,
) -> dict:
    """Import historical posts so daily topic selection never duplicates prior topics."""
    parsed = _parse_rows_payload(raw_text=raw_text, rows=rows)
    created: List[dict] = []
    for row in parsed:
        title = _pick(row, "title", "topic", "headline", "post_title")
        if not title:
            continue
        platform = _pick(row, "platform", default=default_platform).lower().replace(".", "_")
        if platform == "devto":
            platform = "dev_to"
        if platform == "producthunt":
            platform = "product_hunt"
        created.append(
            store.add_old_post(
                company_id=company_id,
                platform=platform,
                title=title,
                body_summary=_pick(row, "body_summary", "summary", "body", "excerpt"),
                published_url=_pick(row, "published_url", "url", "link"),
                published_at=_pick(row, "published_at", "date", "created_at"),
                engagement_notes=_pick(row, "engagement_notes", "notes", "metrics"),
                source="import",
                project_id=project_id,
            )
        )
    return {"company_id": company_id, "project_id": project_id, "imported": len(created)}


class _PageTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._tag: str = ""
        self._skip_depth: int = 0
        self.title: str = ""
        self.meta_description: str = ""
        self.headings: List[str] = []
        self.paragraphs: List[str] = []
        self._buf: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[tuple]) -> None:
        t = tag.lower()
        if t in ("script", "style", "noscript", "svg"):
            self._skip_depth += 1
            return
        if t == "meta":
            attr_map = {k.lower(): (v or "") for k, v in attrs}
            if attr_map.get("name", "").lower() == "description" and attr_map.get("content"):
                self.meta_description = attr_map["content"].strip()
        if t in ("title", "h1", "h2", "h3", "p"):
            self._tag = t
            self._buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("script", "style", "noscript", "svg"):
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if t == self._tag and self._buf:
            text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
            if text:
                if t == "title" and not self.title:
                    self.title = text[:180]
                elif t in ("h1", "h2", "h3") and len(self.headings) < 20:
                    self.headings.append(text[:140])
                elif t == "p" and len(text) >= 25 and len(self.paragraphs) < 12:
                    self.paragraphs.append(text[:300])
            self._tag = ""
            self._buf = []

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0 and self._tag:
            self._buf.append(data)


def sync_website_snapshot(
    store: HubStore,
    *,
    company_id: str,
    url: Optional[str] = None,
    html_override: Optional[str] = None,
    project_id: Optional[int] = None,
) -> dict:
    """Fetch and cache a lightweight website summary inside the company's isolated knowledge folder."""
    company = store.get_company(company_id)
    if not company:
        raise ValueError(f"Unknown company '{company_id}'")
    proj = store.get_project(project_id) if project_id is not None else None
    target_url = (url or (proj.get("project_url") if proj else "") or company.get("website") or "").strip()
    if not target_url:
        raise ValueError(f"No website URL configured for '{company_id}'")
    parsed = urlparse(target_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Website URL must start with http:// or https:// (got '{target_url}')")

    if html_override is not None:
        html = html_override
    else:
        req = urllib.request.Request(
            target_url,
            headers={"User-Agent": "HermesCommunityHub/1.0 (+https://hermes-agent.nousresearch.com)"},
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                html = resp.read(512_000).decode("utf-8", errors="replace")
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as exc:
            raise RuntimeError(f"Could not fetch website '{target_url}': {exc}") from exc

    parser = _PageTextExtractor()
    parser.feed(html)
    snapshot = {
        "url": target_url,
        "title": parser.title,
        "meta_description": parser.meta_description,
        "headings": parser.headings,
        "highlights": parser.paragraphs,
        "synced_at": utc_now(),
    }
    return store.save_website_snapshot(company_id, snapshot, project_id=project_id)
