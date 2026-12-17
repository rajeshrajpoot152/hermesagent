"""Content humanizer & anti-spam quality guard applied to every outbound post and reply."""

from __future__ import annotations

import re
from typing import Dict

# Overused AI clichés that lower reader trust or look automated
_AI_CLICHES = [
    (r"\bin today'?s fast-paced (?:digital )?world,?\s*", ""),
    (r"\bdelve into\b", "explore"),
    (r"\bdelve\b", "look closely"),
    (r"\bgame[- ]changer\b", "practical upgrade"),
    (r"\brevolutioniz(?:e|ing)\b", "improving"),
    (r"\bunlock the power of\b", "use"),
    (r"\btapestry\b", "mix"),
    (r"\btestament to\b", "proof of"),
    (r"\bleverage\b", "use"),
    (r"\bseamless(?:ly)?\b", "smooth"),
]

_TITLE_MAX = {
    "pinterest": 100,
    "dev_to": 128,
    "linkedin": 140,
    "facebook_page": 140,
    "facebook": 140,
    "medium": 140,
    "reddit": 150,
    "quora": 160,
    "product_hunt": 120,
}

_BODY_MAX = {
    "pinterest": 480,
    "linkedin": 2800,
    "facebook_page": 2500,
    "facebook": 2200,
    "reddit": 4000,
    "quora": 4000,
    "product_hunt": 1200,
    "dev_to": 8000,
    "medium": 10000,
}


def humanize_text(text: str) -> str:
    cleaned = (text or "").strip()
    for pat, repl in _AI_CLICHES:
        cleaned = re.sub(pat, repl, cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def normalize_hashtags(raw: str, max_tags: int = 4) -> str:
    items = [t.strip().lstrip("#") for t in re.split(r"[,#\s]+", raw or "") if t.strip()]
    deduped = []
    seen = set()
    for item in items:
        low = item.lower()
        if low not in seen:
            seen.add(low)
            deduped.append(item[:24])
        if len(deduped) >= max_tags:
            break
    return ", ".join(deduped)


def humanize_and_lint_post(platform_id: str, title: str, body: str, hashtags: str = "") -> Dict[str, str]:
    """Strip AI clichés and enforce per-platform length & hashtag safety caps."""
    clean_title = humanize_text(title)[: _TITLE_MAX.get(platform_id, 140)]
    clean_body = humanize_text(body)[: _BODY_MAX.get(platform_id, 4000)]
    max_tags = 0 if platform_id in ("reddit", "quora") else (4 if platform_id == "dev_to" else 5)
    clean_tags = normalize_hashtags(hashtags, max_tags=max_tags) if max_tags > 0 else ""
    return {
        "title": clean_title or "Practical workflow update",
        "body": clean_body,
        "hashtags": clean_tags,
    }
