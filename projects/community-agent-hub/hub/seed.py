"""Optional sample seed data so the Central Dashboard works immediately on first open."""

from __future__ import annotations

from .store import HubStore
from .self_improve import teach_company_agent


def seed_if_empty(store: HubStore) -> bool:
    if store.list_companies():
        return False

    comp_a = store.create_company(
        company_id="sample-company-a",
        name="Sample Company A (DevTools)",
        website="https://example-devtools.invalid",
        tagline="invoice automation, pdf generator, api billing",
        profile_summary="Developer-focused SaaS offering automated PDF invoice generation and billing APIs.",
        brand_voice="concise, technical, helpful, honest about limitations",
        policies="Never spam links; disclose affiliation when recommending our tool.",
        pricing_summary="Free tier up to 200 invoices/month; Pro $19/mo.",
        is_sample=True,
    )
    store.add_product(
        company_id=comp_a["id"],
        name="InvoiceFlow API",
        category="Online Tool",
        url="https://example-devtools.invalid/invoiceflow",
        description="Automated PDF invoice generation and tax-compliant receipt API for SaaS apps.",
        features="REST API, webhook triggers, multi-currency GST/VAT templates, instant PDF export",
        keywords="invoice, pdf invoice, billing api, receipt generator, gst invoice, stripe invoice",
        faqs="Supports Node, Python, and webhooks. Free tier includes 200 PDFs/month.",
    )
    store.add_account(
        company_id=comp_a["id"],
        platform="reddit",
        account_handle="u/company_a_support",
        display_name="Company A Reddit",
        auth_mode="manual_assist",
        approval_required=True,
    )
    store.add_account(
        company_id=comp_a["id"],
        platform="dev_to",
        account_handle="@companya_dev",
        display_name="Company A Dev.to",
        auth_mode="manual_assist",
        approval_required=True,
    )
    store.add_community(
        company_id=comp_a["id"],
        platform="reddit",
        name="r/SaaS",
        url="https://reddit.com/r/SaaS",
        joined_status="authorized",
        rules_notes="No unsolicited self-promotion; answer the technical question first.",
    )
    teach_company_agent(
        store,
        company_id=comp_a["id"],
        teaching="Always explain the free self-hosted/code approach first before mentioning InvoiceFlow API.",
        category="brand_rule",
    )

    comp_b = store.create_company(
        company_id="sample-company-b",
        name="Sample Company B (SEO & Content)",
        website="https://example-growth.invalid",
        tagline="seo audit, keyword research, youtube title optimizer",
        profile_summary="Creator and marketing tools for YouTube SEO, keyword clustering, and content audits.",
        brand_voice="friendly, practical, creator-first, data-backed",
        policies="Share actionable tips before mentioning tools; only use Company B accounts.",
        pricing_summary="Free audit tool; Team plan $29/mo.",
        is_sample=True,
    )
    store.add_product(
        company_id=comp_b["id"],
        name="RankPulse Studio",
        category="SaaS Platform",
        url="https://example-growth.invalid/rankpulse",
        description="Keyword clustering, YouTube title/tag optimization, and content gap analyzer.",
        features="YouTube keyword checker, SERP gap audit, multilingual keyword suggestions",
        keywords="seo, keyword research, youtube seo, video tags, search ranking, content audit",
        faqs="Works for YouTube, blogs, and local SEO.",
    )
    store.add_account(
        company_id=comp_b["id"],
        platform="youtube",
        account_handle="@CompanyBGrowth",
        display_name="Company B YouTube",
        auth_mode="manual_assist",
        approval_required=True,
    )
    store.add_account(
        company_id=comp_b["id"],
        platform="linkedin",
        account_handle="company-b-official",
        display_name="Company B LinkedIn",
        auth_mode="manual_assist",
        approval_required=True,
    )
    store.add_community(
        company_id=comp_b["id"],
        platform="linkedin",
        name="B2B Content & SEO Strategists",
        url="https://linkedin.com/groups/",
        joined_status="authorized",
        rules_notes="Share data-backed insights; human approval required.",
    )
    return True
