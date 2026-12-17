"""Platform catalog and compliance policy for Community Engagement Hub."""

from dataclasses import dataclass, asdict
from typing import Dict, List


@dataclass(frozen=True)
class PlatformSpec:
    id: str
    name: str
    category: str
    default_mode: str  # "official_api" or "manual_assist"
    supports_official_api: bool
    api_env_hint: str
    compliance_note: str
    default_daily_post_cap: int = 1
    min_cooldown_hours: int = 6
    post_format_hint: str = ""


PLATFORMS: Dict[str, PlatformSpec] = {
    "linkedin": PlatformSpec(
        id="linkedin",
        name="LinkedIn Company Pages & Communities",
        category="Professional",
        default_mode="manual_assist",
        supports_official_api=True,
        api_env_hint="LINKEDIN_ACCESS_TOKEN + LINKEDIN_ORG_URN (Official Company Page API)",
        compliance_note="Use official Company Page API for daily posts; keep personal profile & comments in manual_assist (never scrape or auto-connect).",
        default_daily_post_cap=1,
        min_cooldown_hours=12,
        post_format_hint="Concise B2B hook (1-2 lines), practical IT insight/case-study breakdown, 3-5 hashtags, subtle CTA.",
    ),
    "pinterest": PlatformSpec(
        id="pinterest",
        name="Pinterest Boards & Pins",
        category="Visual Discovery",
        default_mode="manual_assist",
        supports_official_api=True,
        api_env_hint="PINTEREST_ACCESS_TOKEN + PINTEREST_BOARD_ID (Official Pinterest API v5)",
        compliance_note="Use official Pinterest v5 API or human-reviewed pins; include a clear infographic/visual prompt.",
        default_daily_post_cap=2,
        min_cooldown_hours=4,
        post_format_hint="Keyword-rich Pin title (<=100 chars), benefit-driven description, destination URL, and visual/infographic prompt.",
    ),
    "facebook_page": PlatformSpec(
        id="facebook_page",
        name="Facebook Business Pages",
        category="Social & Pages",
        default_mode="official_api",
        supports_official_api=True,
        api_env_hint="FB_PAGE_ACCESS_TOKEN + FB_PAGE_ID (Official Meta Graph API)",
        compliance_note="Authorized Graph API publishing to your own/client Facebook Pages only (never personal timelines or groups).",
        default_daily_post_cap=2,
        min_cooldown_hours=6,
        post_format_hint="Conversational brand update or quick problem/solution story with clear outcome and page link.",
    ),
    "facebook": PlatformSpec(
        id="facebook",
        name="Facebook Groups & Communities",
        category="Social & Groups",
        default_mode="manual_assist",
        supports_official_api=False,
        api_env_hint="Groups require human posting (use facebook_page for Graph API Pages)",
        compliance_note="Human-assisted drafting only for Facebook Groups to avoid unauthorized automation or account restrictions.",
        default_daily_post_cap=1,
        min_cooldown_hours=12,
        post_format_hint="Peer-to-peer helpful group post without pushy links; ask a thoughtful question.",
    ),
    "dev_to": PlatformSpec(
        id="dev_to",
        name="Dev.to",
        category="Developer Community",
        default_mode="manual_assist",
        supports_official_api=True,
        api_env_hint="DEVTO_API_KEY (Official Forem API)",
        compliance_note="Publish authentic, technically accurate Markdown tutorials/articles; max 1 post/day per company.",
        default_daily_post_cap=1,
        min_cooldown_hours=18,
        post_format_hint="Markdown technical guide with problem context, practical architecture/code snippet, and <=4 Dev.to tags.",
    ),
    "medium": PlatformSpec(
        id="medium",
        name="Medium",
        category="Publishing",
        default_mode="manual_assist",
        supports_official_api=False,
        api_env_hint="Human-assisted publishing (public write API restricted)",
        compliance_note="Draft long-form thought-leadership articles with subtitles & tags for manual publish/import.",
        default_daily_post_cap=1,
        min_cooldown_hours=24,
        post_format_hint="Structured long-form article (title, subtitle, sections, takeaway) ready to paste into Medium.",
    ),
    "reddit": PlatformSpec(
        id="reddit",
        name="Reddit Subreddits & Discussions",
        category="Forums",
        default_mode="manual_assist",
        supports_official_api=True,
        api_env_hint="REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET (Official Reddit Data API)",
        compliance_note="Follow subreddit self-promotion rules strictly; keep human approval enabled to prevent domain/account bans.",
        default_daily_post_cap=1,
        min_cooldown_hours=24,
        post_format_hint="Value-first technical discussion or lessons learned; avoid promotional links unless explicitly allowed.",
    ),
    "quora": PlatformSpec(
        id="quora",
        name="Quora Questions & Discussions",
        category="Q&A",
        default_mode="manual_assist",
        supports_official_api=False,
        api_env_hint="No public write API (Human-assisted draft & review)",
        compliance_note="Draft helpful, detailed Q&A answers for manual posting; automation triggers instant Quora bans.",
        default_daily_post_cap=1,
        min_cooldown_hours=12,
        post_format_hint="Direct Q&A structure: clear 2-sentence answer upfront, step-by-step explanation, and subtle company expertise.",
    ),
    "product_hunt": PlatformSpec(
        id="product_hunt",
        name="Product Hunt Discussions",
        category="Tech & Launches",
        default_mode="manual_assist",
        supports_official_api=True,
        api_env_hint="PRODUCTHUNT_TOKEN (Official GraphQL API)",
        compliance_note="Transparent maker/team disclosure; human approval before posting updates or replies.",
        default_daily_post_cap=1,
        min_cooldown_hours=24,
        post_format_hint="Transparent maker/product update highlighting real problem solved and inviting honest feedback.",
    ),
    "whatsapp": PlatformSpec(
        id="whatsapp",
        name="WhatsApp Business & Communities",
        category="Messaging",
        default_mode="manual_assist",
        supports_official_api=True,
        api_env_hint="WHATSAPP_CLOUD_TOKEN + WHATSAPP_PHONE_NUMBER_ID (Official Business Cloud API)",
        compliance_note="Use Official Business Cloud API for authorized 24h customer replies only; never automate personal WhatsApp Web blasts.",
        default_daily_post_cap=5,
        min_cooldown_hours=0,
        post_format_hint="Short, warm, mobile-friendly WhatsApp reply with clear next step.",
    ),
    "telegram": PlatformSpec(
        id="telegram",
        name="Telegram Groups & Channels",
        category="Messaging",
        default_mode="official_api",
        supports_official_api=True,
        api_env_hint="TELEGRAM_BOT_TOKEN (Official Bot API)",
        compliance_note="Authorized Bot API only in groups/channels where the bot is explicitly added.",
        default_daily_post_cap=2,
        min_cooldown_hours=4,
    ),
    "youtube": PlatformSpec(
        id="youtube",
        name="YouTube Comments & Live Chats",
        category="Video",
        default_mode="manual_assist",
        supports_official_api=True,
        api_env_hint="YOUTUBE_API_KEY / OAuth2 (YouTube Data API v3)",
        compliance_note="Use official Data API v3 with approval gate to prevent comment spam.",
        default_daily_post_cap=2,
        min_cooldown_hours=4,
    ),
    "discord": PlatformSpec(
        id="discord",
        name="Discord Servers & Communities",
        category="Messaging",
        default_mode="official_api",
        supports_official_api=True,
        api_env_hint="DISCORD_BOT_TOKEN (Official Discord Bot API)",
        compliance_note="Authorized Bot API only on servers that granted bot permissions.",
        default_daily_post_cap=2,
        min_cooldown_hours=4,
    ),
    "x": PlatformSpec(
        id="x",
        name="X (Twitter) Communities",
        category="Social & Microblog",
        default_mode="manual_assist",
        supports_official_api=True,
        api_env_hint="X_BEARER_TOKEN / OAuth2 (Official X API v2)",
        compliance_note="Official API v2 with rate-limit awareness and approval before posting.",
        default_daily_post_cap=2,
        min_cooldown_hours=4,
    ),
    "indie_hackers": PlatformSpec(
        id="indie_hackers",
        name="Indie Hackers",
        category="Tech & Founders",
        default_mode="manual_assist",
        supports_official_api=False,
        api_env_hint="No public write API (Human-assisted draft & review)",
        compliance_note="Value-first founder insights; manual human posting.",
        default_daily_post_cap=1,
        min_cooldown_hours=24,
    ),
    "forum": PlatformSpec(
        id="forum",
        name="International Forums & Other Communities",
        category="Forums",
        default_mode="manual_assist",
        supports_official_api=False,
        api_env_hint="Discourse API or Human-assisted posting",
        compliance_note="Respect forum rules, anti-spam limits, and disclosure guidelines.",
        default_daily_post_cap=1,
        min_cooldown_hours=12,
    ),
}


def list_platforms() -> List[dict]:
    return [asdict(spec) for spec in PLATFORMS.values()]


def get_platform(platform_id: str) -> PlatformSpec:
    key = (platform_id or "").strip().lower()
    if key not in PLATFORMS:
        raise ValueError(f"Unsupported platform '{platform_id}'. Allowed: {', '.join(sorted(PLATFORMS))}")
    return PLATFORMS[key]
