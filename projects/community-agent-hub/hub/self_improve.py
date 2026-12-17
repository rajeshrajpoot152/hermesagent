"""Per-company isolated self-improvement and teaching engine."""

from __future__ import annotations

from typing import Optional

from .store import HubStore


def teach_company_agent(
    store: HubStore,
    *,
    company_id: str,
    teaching: str,
    category: str = "user_teaching",
) -> dict:
    """Persist a user-provided rule, correction, or FAQ strictly inside one company's memory."""
    clean = (teaching or "").strip()
    if not clean:
        raise ValueError("Teaching text cannot be empty")
    return store.add_learning(
        company_id=company_id,
        event_type=category,
        lesson=clean,
    )


def record_engagement_feedback(
    store: HubStore,
    *,
    engagement: dict,
    decision: str,
    edited_reply: Optional[str] = None,
    reason: str = "",
) -> Optional[dict]:
    """Learn from human approval, edits, or rejection without crossing company boundaries."""
    company_id = engagement["company_id"]
    platform = engagement["platform"]
    if decision == "rejected":
        note = (
            f"Avoid similar reply on {platform} ({engagement.get('thread_title', '')[:60]}): "
            f"{reason or 'marked not relevant or too promotional'}."
        )
        return store.add_learning(
            company_id=company_id,
            engagement_id=engagement["id"],
            event_type="rejection_feedback",
            lesson=note,
        )

    draft = (engagement.get("draft_reply") or "").strip()
    final = (edited_reply if edited_reply is not None else draft).strip()
    if edited_reply is not None and final and final != draft:
        note = (
            f"Human improved {platform} reply style/content for '{engagement.get('thread_title', '')[:50]}'. "
            f"Preferred phrasing sample: {final[:220]}"
        )
        return store.add_learning(
            company_id=company_id,
            engagement_id=engagement["id"],
            event_type="human_edit_improvement",
            lesson=note,
        )

    if decision == "approved":
        note = (
            f"Approved {platform} engagement pattern for '{engagement.get('thread_title', '')[:50]}' "
            f"(score={engagement.get('relevance_score', 0):.2f})."
        )
        return store.add_learning(
            company_id=company_id,
            engagement_id=engagement["id"],
            event_type="approved_pattern",
            lesson=note,
        )
    return None
