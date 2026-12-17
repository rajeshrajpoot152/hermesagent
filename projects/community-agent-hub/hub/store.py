"""Isolated multi-company storage, strict account binding, and compliance guards."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .platforms import get_platform


class CrossCompanyViolationError(RuntimeError):
    """Raised whenever an operation tries to mix data or accounts across companies."""


class ComplianceViolationError(RuntimeError):
    """Raised whenever an action violates platform compliance, anti-spam, or approval rules."""


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", (text or "").strip().lower()).strip("-")
    return cleaned or "company"


class HubStore:
    """SQLite + per-company isolated filesystem store."""

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = Path(root_dir)
        self.data_dir = self.root_dir / "data"
        self.companies_dir = self.root_dir / "companies"
        self.db_path = self.data_dir / "hub.db"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.companies_dir.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS companies (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    website TEXT NOT NULL DEFAULT '',
                    tagline TEXT NOT NULL DEFAULT '',
                    profile_summary TEXT NOT NULL DEFAULT '',
                    brand_voice TEXT NOT NULL DEFAULT 'helpful, honest, non-promotional',
                    policies TEXT NOT NULL DEFAULT '',
                    pricing_summary TEXT NOT NULL DEFAULT '',
                    agent_status TEXT NOT NULL DEFAULT 'active',
                    is_sample INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'product',
                    url TEXT NOT NULL DEFAULT '',
                    description TEXT NOT NULL DEFAULT '',
                    features TEXT NOT NULL DEFAULT '',
                    keywords TEXT NOT NULL DEFAULT '',
                    faqs TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS accounts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
                    platform TEXT NOT NULL,
                    account_handle TEXT NOT NULL,
                    display_name TEXT NOT NULL DEFAULT '',
                    auth_mode TEXT NOT NULL DEFAULT 'manual_assist',
                    credential_env_var TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'connected',
                    approval_required INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    UNIQUE(company_id, platform, account_handle)
                );

                CREATE TABLE IF NOT EXISTS communities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
                    platform TEXT NOT NULL,
                    name TEXT NOT NULL,
                    url TEXT NOT NULL DEFAULT '',
                    joined_status TEXT NOT NULL DEFAULT 'authorized',
                    rules_notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS engagements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
                    account_id INTEGER REFERENCES accounts(id),
                    platform TEXT NOT NULL,
                    community_name TEXT NOT NULL DEFAULT '',
                    thread_title TEXT NOT NULL,
                    thread_url TEXT NOT NULL DEFAULT '',
                    author_name TEXT NOT NULL DEFAULT '',
                    inbound_message TEXT NOT NULL,
                    matched_product_id INTEGER REFERENCES products(id),
                    relevance_score REAL NOT NULL DEFAULT 0.0,
                    match_reason TEXT NOT NULL DEFAULT '',
                    should_share_link INTEGER NOT NULL DEFAULT 0,
                    shared_link TEXT NOT NULL DEFAULT '',
                    draft_reply TEXT NOT NULL DEFAULT '',
                    final_reply TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'pending_approval',
                    compliance_mode TEXT NOT NULL DEFAULT 'manual_assist',
                    dedupe_hash TEXT NOT NULL DEFAULT '',
                    rejection_reason TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS learning_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
                    engagement_id INTEGER REFERENCES engagements(id) ON DELETE SET NULL,
                    event_type TEXT NOT NULL,
                    lesson TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS company_projects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
                    title TEXT NOT NULL,
                    client_domain TEXT NOT NULL DEFAULT '',
                    summary TEXT NOT NULL DEFAULT '',
                    tech_stack TEXT NOT NULL DEFAULT '',
                    outcomes TEXT NOT NULL DEFAULT '',
                    project_url TEXT NOT NULL DEFAULT '',
                    keywords TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS search_insights (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
                    source TEXT NOT NULL,
                    query TEXT NOT NULL DEFAULT '',
                    page_url TEXT NOT NULL DEFAULT '',
                    impressions INTEGER NOT NULL DEFAULT 0,
                    clicks INTEGER NOT NULL DEFAULT 0,
                    ctr REAL NOT NULL DEFAULT 0.0,
                    position REAL NOT NULL DEFAULT 0.0,
                    imported_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS old_posts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
                    platform TEXT NOT NULL,
                    title TEXT NOT NULL,
                    body_summary TEXT NOT NULL DEFAULT '',
                    topic_hash TEXT NOT NULL,
                    published_url TEXT NOT NULL DEFAULT '',
                    published_at TEXT NOT NULL DEFAULT '',
                    engagement_notes TEXT NOT NULL DEFAULT '',
                    source TEXT NOT NULL DEFAULT 'import',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS daily_posts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
                    project_id INTEGER REFERENCES company_projects(id) ON DELETE SET NULL,
                    account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
                    platform TEXT NOT NULL,
                    scheduled_date TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    topic_hash TEXT NOT NULL,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    hashtags TEXT NOT NULL DEFAULT '',
                    media_prompt TEXT NOT NULL DEFAULT '',
                    media_url TEXT NOT NULL DEFAULT '',
                    source_insight TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'draft',
                    compliance_mode TEXT NOT NULL DEFAULT 'manual_assist',
                    external_post_id TEXT NOT NULL DEFAULT '',
                    external_url TEXT NOT NULL DEFAULT '',
                    rejection_reason TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS whatsapp_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
                    project_id INTEGER REFERENCES company_projects(id) ON DELETE SET NULL,
                    account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
                    phone_number_id TEXT NOT NULL DEFAULT '',
                    from_phone TEXT NOT NULL,
                    customer_name TEXT NOT NULL DEFAULT '',
                    message_text TEXT NOT NULL,
                    lead_category TEXT NOT NULL DEFAULT 'General',
                    lead_summary TEXT NOT NULL DEFAULT '',
                    draft_reply TEXT NOT NULL DEFAULT '',
                    final_reply TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'pending',
                    external_msg_id TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS run_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_type TEXT NOT NULL,
                    scope TEXT NOT NULL DEFAULT 'all',
                    status TEXT NOT NULL DEFAULT 'ok',
                    summary_json TEXT NOT NULL DEFAULT '{}',
                    started_at TEXT NOT NULL,
                    finished_at TEXT NOT NULL
                );
                """
            )
            # Safe schema migration for existing hub.db databases
            table_migrations = {
                "accounts": {
                    "auto_publish": "INTEGER NOT NULL DEFAULT 0",
                    "auto_reply": "INTEGER NOT NULL DEFAULT 0",
                    "daily_post_cap": "INTEGER NOT NULL DEFAULT 1",
                    "daily_reply_cap": "INTEGER NOT NULL DEFAULT 10",
                    "target_identifier": "TEXT NOT NULL DEFAULT ''",
                    "project_id": "INTEGER REFERENCES company_projects(id) ON DELETE SET NULL",
                },
                "search_insights": {
                    "project_id": "INTEGER REFERENCES company_projects(id) ON DELETE SET NULL",
                },
                "old_posts": {
                    "project_id": "INTEGER REFERENCES company_projects(id) ON DELETE SET NULL",
                },
                "daily_posts": {
                    "project_id": "INTEGER REFERENCES company_projects(id) ON DELETE SET NULL",
                    "media_url": "TEXT NOT NULL DEFAULT ''",
                },
                "learning_events": {
                    "project_id": "INTEGER REFERENCES company_projects(id) ON DELETE SET NULL",
                },
            }
            for tbl, cols in table_migrations.items():
                existing_cols = {r[1] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()}
                for col, ddl in cols.items():
                    if col not in existing_cols:
                        conn.execute(f"ALTER TABLE {tbl} ADD COLUMN {col} {ddl}")

    def _company_dir(self, company_id: str) -> Path:
        safe_id = slugify(company_id)
        if safe_id != company_id:
            raise CrossCompanyViolationError(f"Invalid company identifier: {company_id}")
        cdir = self.companies_dir / safe_id
        (cdir / "knowledge").mkdir(parents=True, exist_ok=True)
        (cdir / "memory").mkdir(parents=True, exist_ok=True)
        (cdir / "inbox").mkdir(parents=True, exist_ok=True)
        (cdir / "inbox" / "processed").mkdir(parents=True, exist_ok=True)
        (cdir / "projects").mkdir(parents=True, exist_ok=True)
        return cdir

    def _project_dir(self, company_id: str, project_title_or_slug: str) -> Path:
        cdir = self._company_dir(company_id)
        pdir = cdir / "projects" / slugify(project_title_or_slug)
        for sub in ("knowledge", "memory", "inbox", "inbox/processed"):
            (pdir / sub).mkdir(parents=True, exist_ok=True)
        lessons_file = pdir / "memory" / "lessons.md"
        if not lessons_file.exists():
            lessons_file.write_text(
                f"# {project_title_or_slug} — Isolated Project Memory\n\n"
                f"Company `{company_id}` · Project `{slugify(project_title_or_slug)}`.\n",
                encoding="utf-8",
            )
        return pdir

    def _sync_company_files(self, company_id: str) -> None:
        """Persist isolated JSON snapshots inside companies/<company_id>/."""
        cdir = self._company_dir(company_id)
        company = self.get_company(company_id)
        if not company:
            return
        products = self.list_products(company_id)
        accounts = self.list_accounts(company_id)
        communities = self.list_communities(company_id)
        (cdir / "company.json").write_text(json.dumps(company, indent=2, ensure_ascii=False), encoding="utf-8")
        (cdir / "products.json").write_text(json.dumps(products, indent=2, ensure_ascii=False), encoding="utf-8")
        (cdir / "accounts.json").write_text(json.dumps(accounts, indent=2, ensure_ascii=False), encoding="utf-8")
        (cdir / "communities.json").write_text(json.dumps(communities, indent=2, ensure_ascii=False), encoding="utf-8")
        lessons_file = cdir / "memory" / "lessons.md"
        if not lessons_file.exists():
            lessons_file.write_text(
                f"# {company['name']} — Self-Improvement Lessons\n\n"
                f"Isolated memory for `{company_id}`. Never mix with other companies.\n",
                encoding="utf-8",
            )

    # ------------------------------------------------------------------
    # Companies
    # ------------------------------------------------------------------
    def create_company(
        self,
        *,
        name: str,
        company_id: Optional[str] = None,
        website: str = "",
        tagline: str = "",
        profile_summary: str = "",
        brand_voice: str = "helpful, transparent, practical, non-spammy",
        policies: str = "",
        pricing_summary: str = "",
        agent_status: str = "active",
        is_sample: bool = False,
    ) -> dict:
        cid = slugify(company_id or name)
        now = utc_now()
        with self._conn() as conn:
            existing = conn.execute("SELECT id FROM companies WHERE id = ?", (cid,)).fetchone()
            if existing:
                raise ValueError(f"Company '{cid}' already exists.")
            conn.execute(
                """
                INSERT INTO companies (
                    id, name, website, tagline, profile_summary, brand_voice,
                    policies, pricing_summary, agent_status, is_sample, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cid, name.strip(), website.strip(), tagline.strip(), profile_summary.strip(),
                    brand_voice.strip(), policies.strip(), pricing_summary.strip(),
                    agent_status, 1 if is_sample else 0, now, now,
                ),
            )
        self._sync_company_files(cid)
        return self.get_company(cid)  # type: ignore[return-value]

    def get_company(self, company_id: str) -> Optional[dict]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
            return dict(row) if row else None

    def list_companies(self) -> List[dict]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM companies ORDER BY created_at ASC").fetchall()
            return [dict(r) for r in rows]

    def delete_company(self, company_id: str) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM companies WHERE id = ?", (company_id,))

    def clear_sample_companies(self) -> int:
        import shutil
        with self._conn() as conn:
            rows = conn.execute("SELECT id FROM companies WHERE is_sample = 1").fetchall()
            sample_ids = [r["id"] for r in rows]
            conn.execute("DELETE FROM companies WHERE is_sample = 1")
        for cid in sample_ids:
            cdir = self.companies_dir / slugify(cid)
            if cdir.exists():
                shutil.rmtree(cdir, ignore_errors=True)
        return len(sample_ids)

    def toggle_agent_status(self, company_id: str, status: str) -> dict:
        if status not in ("active", "paused"):
            raise ValueError("status must be 'active' or 'paused'")
        with self._conn() as conn:
            conn.execute(
                "UPDATE companies SET agent_status = ?, updated_at = ? WHERE id = ?",
                (status, utc_now(), company_id),
            )
        self._sync_company_files(company_id)
        company = self.get_company(company_id)
        if not company:
            raise ValueError(f"Company '{company_id}' not found")
        return company

    # ------------------------------------------------------------------
    # Products & Services (strictly per company)
    # ------------------------------------------------------------------
    def add_product(
        self,
        *,
        company_id: str,
        name: str,
        category: str = "product",
        url: str = "",
        description: str = "",
        features: str = "",
        keywords: str = "",
        faqs: str = "",
    ) -> dict:
        if not self.get_company(company_id):
            raise ValueError(f"Unknown company '{company_id}'")
        now = utc_now()
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO products (company_id, name, category, url, description, features, keywords, faqs, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    company_id, name.strip(), category.strip(), url.strip(),
                    description.strip(), features.strip(), keywords.strip(), faqs.strip(), now,
                ),
            )
            pid = cur.lastrowid
            row = conn.execute("SELECT * FROM products WHERE id = ?", (pid,)).fetchone()
        self._sync_company_files(company_id)
        return dict(row)

    def list_products(self, company_id: str) -> List[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM products WHERE company_id = ? ORDER BY id ASC",
                (company_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Accounts (strict company binding)
    # ------------------------------------------------------------------
    def add_account(
        self,
        *,
        company_id: str,
        platform: str,
        account_handle: str,
        display_name: str = "",
        auth_mode: Optional[str] = None,
        credential_env_var: str = "",
        approval_required: bool = True,
        auto_publish: bool = False,
        auto_reply: bool = False,
        daily_post_cap: Optional[int] = None,
        daily_reply_cap: int = 10,
        target_identifier: str = "",
        project_id: Optional[int] = None,
    ) -> dict:
        if not self.get_company(company_id):
            raise ValueError(f"Unknown company '{company_id}'")
        if project_id is not None:
            proj = self.get_project(project_id)
            if not proj or proj["company_id"] != company_id:
                raise CrossCompanyViolationError(f"Project #{project_id} does not belong to company '{company_id}'.")
        spec = get_platform(platform)
        mode = auth_mode or spec.default_mode
        if mode not in ("official_api", "manual_assist"):
            raise ValueError("auth_mode must be 'official_api' or 'manual_assist'")
        if mode == "official_api" and not spec.supports_official_api:
            raise ComplianceViolationError(
                f"Platform '{spec.name}' does not support compliant write automation; use 'manual_assist'."
            )
        if auto_publish and mode != "official_api":
            raise ComplianceViolationError(
                f"Auto-publish is forbidden on '{spec.name}' ({mode}); keep auto_publish disabled to protect account safety."
            )
        if auto_reply and mode != "official_api":
            raise ComplianceViolationError(
                f"Auto-reply is forbidden on '{spec.name}' ({mode}); enable official_api first."
            )
        cap = int(daily_post_cap) if daily_post_cap is not None else spec.default_daily_post_cap
        cap = max(1, min(cap, 10))
        now = utc_now()
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO accounts (
                    company_id, project_id, platform, account_handle, display_name,
                    auth_mode, credential_env_var, status, approval_required,
                    auto_publish, auto_reply, daily_post_cap, daily_reply_cap, target_identifier, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'connected', ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    company_id, project_id, spec.id, account_handle.strip(),
                    (display_name or account_handle).strip(),
                    mode, credential_env_var.strip(), 1 if approval_required else 0,
                    1 if auto_publish else 0, 1 if auto_reply else 0, cap, max(1, int(daily_reply_cap)),
                    target_identifier.strip(), now,
                ),
            )
            aid = cur.lastrowid
            row = conn.execute("SELECT * FROM accounts WHERE id = ?", (aid,)).fetchone()
        self._sync_company_files(company_id)
        return dict(row)

    def list_accounts(self, company_id: Optional[str] = None, project_id: Optional[int] = None) -> List[dict]:
        with self._conn() as conn:
            if company_id and project_id is not None:
                rows = conn.execute(
                    "SELECT * FROM accounts WHERE company_id = ? AND (project_id = ? OR project_id IS NULL) ORDER BY platform ASC",
                    (company_id, int(project_id)),
                ).fetchall()
            elif company_id:
                rows = conn.execute(
                    "SELECT * FROM accounts WHERE company_id = ? ORDER BY platform ASC",
                    (company_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM accounts ORDER BY company_id, platform ASC").fetchall()
            return [dict(r) for r in rows]

    def resolve_company_account(
        self,
        company_id: str,
        platform: str,
        account_id: Optional[int] = None,
        project_id: Optional[int] = None,
    ) -> Optional[dict]:
        spec = get_platform(platform)
        with self._conn() as conn:
            if account_id is not None:
                row = conn.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
                if not row:
                    raise ValueError(f"Account #{account_id} not found")
                if row["company_id"] != company_id:
                    raise CrossCompanyViolationError(
                        f"Blocked cross-company account use: account #{account_id} belongs to "
                        f"'{row['company_id']}', cannot post for '{company_id}'."
                    )
                if row["platform"] != spec.id:
                    raise CrossCompanyViolationError(
                        f"Account #{account_id} is on '{row['platform']}', not '{spec.id}'."
                    )
                if project_id is not None and row["project_id"] is not None and int(row["project_id"]) != int(project_id):
                    raise CrossCompanyViolationError(
                        f"Account #{account_id} is bound to project #{row['project_id']}, not project #{project_id}."
                    )
                return dict(row)
            if project_id is not None:
                row = conn.execute(
                    """
                    SELECT * FROM accounts
                    WHERE company_id = ? AND platform = ? AND status = 'connected'
                      AND (project_id = ? OR project_id IS NULL)
                    ORDER BY CASE WHEN project_id = ? THEN 0 ELSE 1 END, id ASC LIMIT 1
                    """,
                    (company_id, spec.id, int(project_id), int(project_id)),
                ).fetchone()
                return dict(row) if row else None
            row = conn.execute(
                "SELECT * FROM accounts WHERE company_id = ? AND platform = ? AND status = 'connected' ORDER BY id ASC LIMIT 1",
                (company_id, spec.id),
            ).fetchone()
            return dict(row) if row else None

    # ------------------------------------------------------------------
    # Communities
    # ------------------------------------------------------------------
    def add_community(
        self,
        *,
        company_id: str,
        platform: str,
        name: str,
        url: str = "",
        joined_status: str = "authorized",
        rules_notes: str = "",
    ) -> dict:
        if not self.get_company(company_id):
            raise ValueError(f"Unknown company '{company_id}'")
        spec = get_platform(platform)
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO communities (company_id, platform, name, url, joined_status, rules_notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (company_id, spec.id, name.strip(), url.strip(), joined_status.strip(), rules_notes.strip(), utc_now()),
            )
            row = conn.execute("SELECT * FROM communities WHERE id = ?", (cur.lastrowid,)).fetchone()
        self._sync_company_files(company_id)
        return dict(row)

    def list_communities(self, company_id: Optional[str] = None) -> List[dict]:
        with self._conn() as conn:
            if company_id:
                rows = conn.execute(
                    "SELECT * FROM communities WHERE company_id = ? ORDER BY id DESC",
                    (company_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM communities ORDER BY id DESC").fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Engagements & Anti-Spam Deduplication
    # ------------------------------------------------------------------
    @staticmethod
    def compute_dedupe_hash(company_id: str, platform: str, thread_url: str, thread_title: str) -> str:
        key = f"{company_id}|{platform}|{thread_url.strip().lower()}|{thread_title.strip().lower()}"
        return hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]

    def create_engagement(
        self,
        *,
        company_id: str,
        account_id: Optional[int],
        platform: str,
        community_name: str,
        thread_title: str,
        thread_url: str,
        author_name: str,
        inbound_message: str,
        matched_product_id: Optional[int],
        relevance_score: float,
        match_reason: str,
        should_share_link: bool,
        shared_link: str,
        draft_reply: str,
        status: str,
        compliance_mode: str,
    ) -> dict:
        spec = get_platform(platform)
        if account_id is not None:
            self.resolve_company_account(company_id, spec.id, account_id)

        dedupe_hash = self.compute_dedupe_hash(company_id, spec.id, thread_url, thread_title)
        with self._conn() as conn:
            dup = conn.execute(
                """
                SELECT id, status FROM engagements
                WHERE dedupe_hash = ? AND status IN ('pending_approval', 'approved', 'sent')
                LIMIT 1
                """,
                (dedupe_hash,),
            ).fetchone()
            if dup and status != "skipped_no_match":
                raise ComplianceViolationError(
                    f"Anti-spam guard: engagement #{dup['id']} ({dup['status']}) already exists for this thread and company."
                )

            now = utc_now()
            cur = conn.execute(
                """
                INSERT INTO engagements (
                    company_id, account_id, platform, community_name, thread_title, thread_url,
                    author_name, inbound_message, matched_product_id, relevance_score,
                    match_reason, should_share_link, shared_link, draft_reply, final_reply,
                    status, compliance_mode, dedupe_hash, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, ?, ?, ?, ?)
                """,
                (
                    company_id, account_id, spec.id, community_name.strip(), thread_title.strip(),
                    thread_url.strip(), author_name.strip(), inbound_message.strip(),
                    matched_product_id, float(relevance_score), match_reason.strip(),
                    1 if should_share_link else 0, shared_link.strip(), draft_reply.strip(),
                    status, compliance_mode, dedupe_hash, now, now,
                ),
            )
            row = conn.execute("SELECT * FROM engagements WHERE id = ?", (cur.lastrowid,)).fetchone()
            result = dict(row)
        self._append_company_conversation(company_id, result)
        return result

    def _append_company_conversation(self, company_id: str, record: dict) -> None:
        cdir = self._company_dir(company_id)
        log_path = cdir / "memory" / "conversations.jsonl"
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    def get_engagement(self, engagement_id: int) -> Optional[dict]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM engagements WHERE id = ?", (engagement_id,)).fetchone()
            return dict(row) if row else None

    def list_engagements(
        self,
        *,
        company_id: Optional[str] = None,
        platform: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> List[dict]:
        clauses: List[str] = []
        params: List[Any] = []
        if company_id:
            clauses.append("e.company_id = ?")
            params.append(company_id)
        if platform:
            clauses.append("e.platform = ?")
            params.append(platform)
        if status:
            clauses.append("e.status = ?")
            params.append(status)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT e.*, c.name AS company_name, p.name AS product_name,
                   a.account_handle AS account_handle
            FROM engagements e
            LEFT JOIN companies c ON c.id = e.company_id
            LEFT JOIN products p ON p.id = e.matched_product_id
            LEFT JOIN accounts a ON a.id = e.account_id
            {where}
            ORDER BY e.id DESC
            LIMIT ?
        """
        params.append(int(limit))
        with self._conn() as conn:
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def approve_engagement(self, engagement_id: int, edited_reply: Optional[str] = None, mark_sent: bool = False) -> dict:
        eng = self.get_engagement(engagement_id)
        if not eng:
            raise ValueError(f"Engagement #{engagement_id} not found")
        if eng["account_id"] is not None:
            # Hard cross-company isolation check before approval/dispatch
            self.resolve_company_account(eng["company_id"], eng["platform"], eng["account_id"])
        final_text = (edited_reply if edited_reply is not None else eng["draft_reply"]).strip()
        if not final_text:
            raise ValueError("Reply text cannot be empty")
        new_status = "sent" if (mark_sent and eng["compliance_mode"] == "official_api") else "approved"
        with self._conn() as conn:
            conn.execute(
                "UPDATE engagements SET final_reply = ?, status = ?, updated_at = ? WHERE id = ?",
                (final_text, new_status, utc_now(), engagement_id),
            )
        updated = self.get_engagement(engagement_id)
        assert updated is not None
        self._append_company_conversation(eng["company_id"], {"action": new_status, **updated})
        return updated

    def reject_engagement(self, engagement_id: int, reason: str = "") -> dict:
        eng = self.get_engagement(engagement_id)
        if not eng:
            raise ValueError(f"Engagement #{engagement_id} not found")
        with self._conn() as conn:
            conn.execute(
                "UPDATE engagements SET status = 'rejected', rejection_reason = ?, updated_at = ? WHERE id = ?",
                (reason.strip(), utc_now(), engagement_id),
            )
        updated = self.get_engagement(engagement_id)
        assert updated is not None
        return updated

    # ------------------------------------------------------------------
    # Company-Isolated Memory & Lessons
    # ------------------------------------------------------------------
    def add_learning(
        self,
        *,
        company_id: str,
        event_type: str,
        lesson: str,
        engagement_id: Optional[int] = None,
        project_id: Optional[int] = None,
    ) -> dict:
        if not self.get_company(company_id):
            raise ValueError(f"Unknown company '{company_id}'")
        if project_id is not None:
            proj = self.get_project(project_id)
            if not proj or proj["company_id"] != company_id:
                raise CrossCompanyViolationError(f"Project #{project_id} does not belong to company '{company_id}'.")
        now = utc_now()
        clean_lesson = lesson.strip()
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO learning_events (company_id, project_id, engagement_id, event_type, lesson, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (company_id, project_id, engagement_id, event_type.strip(), clean_lesson, now),
            )
            row = conn.execute("SELECT * FROM learning_events WHERE id = ?", (cur.lastrowid,)).fetchone()
        if project_id is not None:
            proj = self.get_project(project_id)
            assert proj is not None
            lessons_path = self._project_dir(company_id, proj["title"]) / "memory" / "lessons.md"
        else:
            lessons_path = self._company_dir(company_id) / "memory" / "lessons.md"
        with lessons_path.open("a", encoding="utf-8") as fh:
            fh.write(f"\n- [{now}] ({event_type}): {clean_lesson}\n")
        return dict(row)

    def list_learnings(self, company_id: str, limit: int = 30, project_id: Optional[int] = None) -> List[dict]:
        with self._conn() as conn:
            if project_id is not None:
                rows = conn.execute(
                    "SELECT * FROM learning_events WHERE company_id = ? AND (project_id = ? OR project_id IS NULL) ORDER BY id DESC LIMIT ?",
                    (company_id, int(project_id), int(limit)),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM learning_events WHERE company_id = ? ORDER BY id DESC LIMIT ?",
                    (company_id, int(limit)),
                ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Company Master Data: Projects, Search Insights (GSC/Bing), Old Posts, Website
    # ------------------------------------------------------------------
    @staticmethod
    def compute_topic_hash(title_or_topic: str) -> str:
        tokens = sorted(set(re.findall(r"[a-z0-9]{3,}", (title_or_topic or "").lower())))
        normalized = " ".join(tokens[:12]) if tokens else (title_or_topic or "").strip().lower()
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:24]

    def add_project(
        self,
        *,
        company_id: str,
        title: str,
        client_domain: str = "",
        summary: str = "",
        tech_stack: str = "",
        outcomes: str = "",
        project_url: str = "",
        keywords: str = "",
    ) -> dict:
        if not self.get_company(company_id):
            raise ValueError(f"Unknown company '{company_id}'")
        now = utc_now()
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO company_projects (
                    company_id, title, client_domain, summary, tech_stack, outcomes, project_url, keywords, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    company_id, title.strip(), client_domain.strip(), summary.strip(),
                    tech_stack.strip(), outcomes.strip(), project_url.strip(), keywords.strip(), now,
                ),
            )
            row = conn.execute("SELECT * FROM company_projects WHERE id = ?", (cur.lastrowid,)).fetchone()
        proj = dict(row)
        pdir = self._project_dir(company_id, proj["title"])
        (pdir / "project.json").write_text(json.dumps(proj, indent=2, ensure_ascii=False), encoding="utf-8")
        self._sync_knowledge_snapshot(company_id, "projects.json", self.list_projects(company_id))
        return proj

    def get_project(self, project_id: int) -> Optional[dict]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM company_projects WHERE id = ?", (int(project_id),)).fetchone()
            return dict(row) if row else None

    def list_projects(self, company_id: Optional[str] = None) -> List[dict]:
        with self._conn() as conn:
            if company_id:
                rows = conn.execute(
                    "SELECT * FROM company_projects WHERE company_id = ? ORDER BY id DESC",
                    (company_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM company_projects ORDER BY company_id, id DESC").fetchall()
            return [dict(r) for r in rows]

    def add_search_insights(self, company_id: str, source: str, rows: List[dict], project_id: Optional[int] = None) -> int:
        if not self.get_company(company_id):
            raise ValueError(f"Unknown company '{company_id}'")
        if project_id is not None:
            proj = self.get_project(project_id)
            if not proj or proj["company_id"] != company_id:
                raise CrossCompanyViolationError(f"Project #{project_id} does not belong to company '{company_id}'.")
        src = source.strip().lower()
        if src not in ("gsc", "bing"):
            raise ValueError("source must be 'gsc' or 'bing'")
        now = utc_now()
        inserted = 0
        with self._conn() as conn:
            for item in rows:
                query = str(item.get("query", "")).strip()
                page_url = str(item.get("page_url", "")).strip()
                if not query and not page_url:
                    continue
                conn.execute(
                    """
                    INSERT INTO search_insights (
                        company_id, project_id, source, query, page_url, impressions, clicks, ctr, position, imported_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        company_id, project_id, src, query, page_url,
                        int(float(item.get("impressions", 0) or 0)),
                        int(float(item.get("clicks", 0) or 0)),
                        float(item.get("ctr", 0.0) or 0.0),
                        float(item.get("position", 0.0) or 0.0),
                        now,
                    ),
                )
                inserted += 1
        self._sync_knowledge_snapshot(company_id, "search_insights.json", self.list_search_insights(company_id, limit=250), project_id=project_id)
        return inserted

    def list_search_insights(
        self,
        company_id: str,
        source: Optional[str] = None,
        limit: int = 150,
        project_id: Optional[int] = None,
    ) -> List[dict]:
        clauses = ["company_id = ?"]
        params: List[Any] = [company_id]
        if source:
            clauses.append("source = ?")
            params.append(source.strip().lower())
        if project_id is not None:
            clauses.append("project_id = ?")
            params.append(int(project_id))
        params.append(int(limit))
        with self._conn() as conn:
            rows = conn.execute(
                f"SELECT * FROM search_insights WHERE {' AND '.join(clauses)} ORDER BY impressions DESC, id DESC LIMIT ?",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def add_old_post(
        self,
        *,
        company_id: str,
        platform: str,
        title: str,
        body_summary: str = "",
        published_url: str = "",
        published_at: str = "",
        engagement_notes: str = "",
        source: str = "import",
        project_id: Optional[int] = None,
    ) -> dict:
        if not self.get_company(company_id):
            raise ValueError(f"Unknown company '{company_id}'")
        if project_id is not None:
            proj = self.get_project(project_id)
            if not proj or proj["company_id"] != company_id:
                raise CrossCompanyViolationError(f"Project #{project_id} does not belong to company '{company_id}'.")
        spec = get_platform(platform)
        topic_hash = self.compute_topic_hash(title)
        now = utc_now()
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO old_posts (
                    company_id, project_id, platform, title, body_summary, topic_hash,
                    published_url, published_at, engagement_notes, source, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    company_id, project_id, spec.id, title.strip(), body_summary.strip(), topic_hash,
                    published_url.strip(), (published_at or now).strip(), engagement_notes.strip(),
                    source.strip(), now,
                ),
            )
            row = conn.execute("SELECT * FROM old_posts WHERE id = ?", (cur.lastrowid,)).fetchone()
        self._sync_knowledge_snapshot(
            company_id,
            "old_posts.json",
            self.list_old_posts(company_id, limit=300, project_id=project_id),
            project_id=project_id,
        )
        return dict(row)

    def list_old_posts(
        self,
        company_id: str,
        platform: Optional[str] = None,
        limit: int = 200,
        project_id: Optional[int] = None,
    ) -> List[dict]:
        clauses = ["company_id = ?"]
        params: List[Any] = [company_id]
        if platform:
            clauses.append("platform = ?")
            params.append(platform.strip().lower())
        if project_id is not None:
            clauses.append("project_id = ?")
            params.append(int(project_id))
        params.append(int(limit))
        with self._conn() as conn:
            rows = conn.execute(
                f"SELECT * FROM old_posts WHERE {' AND '.join(clauses)} ORDER BY id DESC LIMIT ?",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def has_similar_old_post(self, company_id: str, title_or_topic: str, project_id: Optional[int] = None) -> bool:
        target_hash = self.compute_topic_hash(title_or_topic)
        target_tokens = set(re.findall(r"[a-z0-9]{3,}", (title_or_topic or "").lower()))
        scope_sql = "company_id = ? AND project_id = ?" if project_id is not None else "company_id = ?"
        scope_params: tuple = (company_id, int(project_id)) if project_id is not None else (company_id,)
        with self._conn() as conn:
            exact = conn.execute(
                f"SELECT id FROM old_posts WHERE {scope_sql} AND topic_hash = ? LIMIT 1",
                (*scope_params, target_hash),
            ).fetchone()
            if exact:
                return True
            if not target_tokens:
                return False
            rows = conn.execute(
                f"SELECT title FROM old_posts WHERE {scope_sql} ORDER BY id DESC LIMIT 200",
                scope_params,
            ).fetchall()
            for r in rows:
                prev_tokens = set(re.findall(r"[a-z0-9]{3,}", (r["title"] or "").lower()))
                if prev_tokens and len(target_tokens & prev_tokens) / max(len(target_tokens), len(prev_tokens)) >= 0.72:
                    return True
        return False

    def save_website_snapshot(self, company_id: str, snapshot: dict, project_id: Optional[int] = None) -> dict:
        if not self.get_company(company_id):
            raise ValueError(f"Unknown company '{company_id}'")
        self._sync_knowledge_snapshot(company_id, "website_snapshot.json", snapshot, project_id=project_id)
        return snapshot

    def get_website_snapshot(self, company_id: str, project_id: Optional[int] = None) -> Optional[dict]:
        if project_id is not None:
            proj = self.get_project(project_id)
            if proj and proj["company_id"] == company_id:
                ppath = self._project_dir(company_id, proj["title"]) / "knowledge" / "website_snapshot.json"
                if ppath.exists():
                    try:
                        return json.loads(ppath.read_text(encoding="utf-8"))
                    except Exception:
                        pass
        cdir = self._company_dir(company_id)
        path = cdir / "knowledge" / "website_snapshot.json"
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None

    def _sync_knowledge_snapshot(
        self,
        company_id: str,
        filename: str,
        payload: Any,
        project_id: Optional[int] = None,
    ) -> None:
        if project_id is not None:
            proj = self.get_project(project_id)
            if proj and proj["company_id"] == company_id:
                pdir = self._project_dir(company_id, proj["title"])
                (pdir / "knowledge" / filename).write_text(
                    json.dumps(payload, indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )
                return
        cdir = self._company_dir(company_id)
        (cdir / "knowledge" / filename).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    # ------------------------------------------------------------------
    # Daily Outbound Posts & Safe Rate-Limiting
    # ------------------------------------------------------------------
    def count_daily_posts_for_date(
        self,
        company_id: str,
        platform: str,
        scheduled_date: str,
        statuses: tuple = ("published",),
        project_id: Optional[int] = None,
    ) -> int:
        placeholders = ",".join("?" for _ in statuses)
        clauses = ["company_id = ?", "platform = ?", "scheduled_date = ?", f"status IN ({placeholders})"]
        params: List[Any] = [company_id, platform, scheduled_date, *statuses]
        if project_id is not None:
            clauses.append("project_id = ?")
            params.append(int(project_id))
        with self._conn() as conn:
            row = conn.execute(
                f"SELECT COUNT(*) AS cnt FROM daily_posts WHERE {' AND '.join(clauses)}",
                params,
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def create_daily_post(
        self,
        *,
        company_id: str,
        account_id: Optional[int],
        platform: str,
        scheduled_date: str,
        topic: str,
        title: str,
        body: str,
        hashtags: str = "",
        media_prompt: str = "",
        media_url: str = "",
        source_insight: str = "",
        status: str = "draft",
        compliance_mode: Optional[str] = None,
        project_id: Optional[int] = None,
    ) -> dict:
        spec = get_platform(platform)
        if project_id is not None:
            proj = self.get_project(project_id)
            if not proj or proj["company_id"] != company_id:
                raise CrossCompanyViolationError(f"Project #{project_id} does not belong to company '{company_id}'.")
        if account_id is not None:
            acct = self.resolve_company_account(company_id, spec.id, account_id, project_id=project_id)
            assert acct is not None
            mode = compliance_mode or acct["auth_mode"]
            daily_cap = int(acct.get("daily_post_cap") or spec.default_daily_post_cap)
        else:
            mode = compliance_mode or spec.default_mode
            daily_cap = spec.default_daily_post_cap

        topic_hash = self.compute_topic_hash(topic or title)
        if self.has_similar_old_post(company_id, topic or title, project_id=project_id):
            raise ComplianceViolationError(
                f"Topic deduplication guard: '{topic or title}' closely matches an already-published post for '{company_id}'."
            )

        with self._conn() as conn:
            if project_id is not None:
                existing = conn.execute(
                    """
                    SELECT id FROM daily_posts
                    WHERE company_id = ? AND project_id = ? AND platform = ? AND scheduled_date = ?
                      AND status IN ('draft', 'approved', 'published')
                    """,
                    (company_id, int(project_id), spec.id, scheduled_date),
                ).fetchall()
            else:
                existing = conn.execute(
                    """
                    SELECT id FROM daily_posts
                    WHERE company_id = ? AND platform = ? AND scheduled_date = ?
                      AND status IN ('draft', 'approved', 'published')
                    """,
                    (company_id, spec.id, scheduled_date),
                ).fetchall()
            if len(existing) >= daily_cap:
                raise ComplianceViolationError(
                    f"Daily post cap ({daily_cap}/day) reached for {company_id} on {spec.id} ({scheduled_date})."
                )
            now = utc_now()
            cur = conn.execute(
                """
                INSERT INTO daily_posts (
                    company_id, project_id, account_id, platform, scheduled_date, topic, topic_hash,
                    title, body, hashtags, media_prompt, media_url, source_insight, status,
                    compliance_mode, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    company_id, project_id, account_id, spec.id, scheduled_date, topic.strip(), topic_hash,
                    title.strip(), body.strip(), hashtags.strip(), media_prompt.strip(), media_url.strip(),
                    source_insight.strip(), status, mode, now, now,
                ),
            )
            row = conn.execute("SELECT * FROM daily_posts WHERE id = ?", (cur.lastrowid,)).fetchone()
            record = dict(row)
        cdir = self._company_dir(company_id)
        with (cdir / "posts.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        if project_id is not None:
            proj = self.get_project(project_id)
            if proj:
                pdir = self._project_dir(company_id, proj["title"])
                with (pdir / "posts.jsonl").open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record

    def get_daily_post(self, post_id: int) -> Optional[dict]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM daily_posts WHERE id = ?", (post_id,)).fetchone()
            return dict(row) if row else None

    def list_daily_posts(
        self,
        *,
        company_id: Optional[str] = None,
        project_id: Optional[int] = None,
        platform: Optional[str] = None,
        status: Optional[str] = None,
        scheduled_date: Optional[str] = None,
        limit: int = 120,
    ) -> List[dict]:
        clauses: List[str] = []
        params: List[Any] = []
        if company_id:
            clauses.append("dp.company_id = ?")
            params.append(company_id)
        if project_id is not None:
            clauses.append("dp.project_id = ?")
            params.append(int(project_id))
        if platform:
            clauses.append("dp.platform = ?")
            params.append(platform)
        if status:
            clauses.append("dp.status = ?")
            params.append(status)
        if scheduled_date:
            clauses.append("dp.scheduled_date = ?")
            params.append(scheduled_date)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT dp.*, c.name AS company_name, cp.title AS project_title,
                   a.account_handle AS account_handle,
                   a.credential_env_var AS credential_env_var, a.target_identifier AS target_identifier,
                   a.auto_publish AS account_auto_publish
            FROM daily_posts dp
            LEFT JOIN companies c ON c.id = dp.company_id
            LEFT JOIN company_projects cp ON cp.id = dp.project_id
            LEFT JOIN accounts a ON a.id = dp.account_id
            {where}
            ORDER BY dp.id DESC
            LIMIT ?
        """
        params.append(int(limit))
        with self._conn() as conn:
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def update_daily_post_content(
        self,
        post_id: int,
        *,
        title: Optional[str] = None,
        body: Optional[str] = None,
        hashtags: Optional[str] = None,
        media_url: Optional[str] = None,
    ) -> dict:
        post = self.get_daily_post(post_id)
        if not post:
            raise ValueError(f"Daily post #{post_id} not found")
        new_title = (title if title is not None else post["title"]).strip()
        new_body = (body if body is not None else post["body"]).strip()
        new_tags = (hashtags if hashtags is not None else post["hashtags"]).strip()
        new_media = (media_url if media_url is not None else post.get("media_url", "")).strip()
        if not new_body:
            raise ValueError("Post body cannot be empty")
        with self._conn() as conn:
            conn.execute(
                "UPDATE daily_posts SET title = ?, body = ?, hashtags = ?, media_url = ?, updated_at = ? WHERE id = ?",
                (new_title, new_body, new_tags, new_media, utc_now(), post_id),
            )
        updated = self.get_daily_post(post_id)
        assert updated is not None
        return updated

    def approve_daily_post(self, post_id: int, *, mark_published: bool = False, external_post_id: str = "", external_url: str = "") -> dict:
        post = self.get_daily_post(post_id)
        if not post:
            raise ValueError(f"Daily post #{post_id} not found")
        if post["account_id"] is not None:
            acct = self.resolve_company_account(post["company_id"], post["platform"], post["account_id"], project_id=post.get("project_id"))
            assert acct is not None
            cap = int(acct.get("daily_post_cap") or get_platform(post["platform"]).default_daily_post_cap)
        else:
            cap = get_platform(post["platform"]).default_daily_post_cap

        if mark_published:
            published_today = self.count_daily_posts_for_date(
                post["company_id"],
                post["platform"],
                post["scheduled_date"],
                statuses=("published",),
                project_id=post.get("project_id") if post["account_id"] is None else None,
            )
            if post["status"] != "published" and published_today >= cap:
                raise ComplianceViolationError(
                    f"Anti-ban cap reached: already published {published_today}/{cap} on {post['platform']} today for {post['company_id']}."
                )

        new_status = "published" if mark_published else "approved"
        with self._conn() as conn:
            conn.execute(
                """
                UPDATE daily_posts
                SET status = ?, external_post_id = ?, external_url = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_status, external_post_id.strip(), external_url.strip(), utc_now(), post_id),
            )
        updated = self.get_daily_post(post_id)
        assert updated is not None
        if new_status == "published":
            self.add_old_post(
                company_id=updated["company_id"],
                project_id=updated.get("project_id"),
                platform=updated["platform"],
                title=updated["title"],
                body_summary=updated["body"][:260],
                published_url=external_url,
                published_at=updated["scheduled_date"],
                source="hub_published",
            )
        return updated

    def reject_daily_post(self, post_id: int, reason: str = "") -> dict:
        post = self.get_daily_post(post_id)
        if not post:
            raise ValueError(f"Daily post #{post_id} not found")
        with self._conn() as conn:
            conn.execute(
                "UPDATE daily_posts SET status = 'rejected', rejection_reason = ?, updated_at = ? WHERE id = ?",
                (reason.strip(), utc_now(), post_id),
            )
        updated = self.get_daily_post(post_id)
        assert updated is not None
        self.add_learning(
            company_id=updated["company_id"],
            project_id=updated.get("project_id"),
            event_type="daily_post_rejected",
            lesson=f"Avoid {updated['platform']} post topic '{updated['topic'][:70]}': {reason or 'rejected in review'}.",
        )
        return updated

    # ------------------------------------------------------------------
    # WhatsApp Inbox & Run History
    # ------------------------------------------------------------------
    def add_whatsapp_message(
        self,
        *,
        company_id: str,
        project_id: Optional[int] = None,
        account_id: Optional[int] = None,
        phone_number_id: str = "",
        from_phone: str,
        customer_name: str = "",
        message_text: str,
        lead_category: str = "General",
        lead_summary: str = "",
        draft_reply: str = "",
        status: str = "pending",
        external_msg_id: str = "",
    ) -> dict:
        now = utc_now()
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO whatsapp_messages (
                    company_id, project_id, account_id, phone_number_id, from_phone, customer_name,
                    message_text, lead_category, lead_summary, draft_reply, final_reply, status,
                    external_msg_id, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, ?, ?, ?)
                """,
                (
                    company_id, project_id, account_id, phone_number_id.strip(), from_phone.strip(),
                    customer_name.strip(), message_text.strip(), lead_category.strip(),
                    lead_summary.strip(), draft_reply.strip(), status, external_msg_id.strip(), now, now,
                ),
            )
            row = conn.execute("SELECT * FROM whatsapp_messages WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def get_whatsapp_message(self, msg_id: int) -> Optional[dict]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM whatsapp_messages WHERE id = ?", (int(msg_id),)).fetchone()
            return dict(row) if row else None

    def list_whatsapp_messages(
        self,
        *,
        company_id: Optional[str] = None,
        project_id: Optional[int] = None,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> List[dict]:
        clauses: List[str] = []
        params: List[Any] = []
        if company_id:
            clauses.append("wm.company_id = ?")
            params.append(company_id)
        if project_id is not None:
            clauses.append("wm.project_id = ?")
            params.append(int(project_id))
        if status:
            clauses.append("wm.status = ?")
            params.append(status)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT wm.*, c.name AS company_name, cp.title AS project_title
            FROM whatsapp_messages wm
            LEFT JOIN companies c ON c.id = wm.company_id
            LEFT JOIN company_projects cp ON cp.id = wm.project_id
            {where}
            ORDER BY wm.id DESC
            LIMIT ?
        """
        params.append(int(limit))
        with self._conn() as conn:
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def update_whatsapp_message(
        self,
        msg_id: int,
        *,
        status: Optional[str] = None,
        final_reply: Optional[str] = None,
    ) -> dict:
        row = self.get_whatsapp_message(msg_id)
        if not row:
            raise ValueError(f"WhatsApp message #{msg_id} not found")
        next_status = status or row["status"]
        next_reply = (final_reply if final_reply is not None else (row["final_reply"] or row["draft_reply"])).strip()
        with self._conn() as conn:
            conn.execute(
                "UPDATE whatsapp_messages SET status = ?, final_reply = ?, updated_at = ? WHERE id = ?",
                (next_status, next_reply, utc_now(), int(msg_id)),
            )
        updated = self.get_whatsapp_message(msg_id)
        assert updated is not None
        return updated

    def record_run(self, *, run_type: str, scope: str, status: str, summary: dict, started_at: str) -> dict:
        finished = utc_now()
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO run_history (run_type, scope, status, summary_json, started_at, finished_at) VALUES (?, ?, ?, ?, ?, ?)",
                (run_type, scope, status, json.dumps(summary, ensure_ascii=False), started_at, finished),
            )
            row = conn.execute("SELECT * FROM run_history WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def list_runs(self, limit: int = 30) -> List[dict]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM run_history ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                try:
                    d["summary"] = json.loads(d.get("summary_json") or "{}")
                except Exception:
                    d["summary"] = {}
                out.append(d)
            return out

    # ------------------------------------------------------------------
    # Central Dashboard Analytics
    # ------------------------------------------------------------------
    def get_overview(self) -> dict:
        companies = self.list_companies()
        accounts = self.list_accounts()
        communities = self.list_communities()
        with self._conn() as conn:
            engs = [dict(r) for r in conn.execute("SELECT * FROM engagements").fetchall()]
            learnings_count = conn.execute("SELECT COUNT(*) FROM learning_events").fetchone()[0]
            daily_posts = [dict(r) for r in conn.execute("SELECT * FROM daily_posts").fetchall()]
            projects_count = conn.execute("SELECT COUNT(*) FROM company_projects").fetchone()[0]
            insights_count = conn.execute("SELECT COUNT(*) FROM search_insights").fetchone()[0]
            old_posts_count = conn.execute("SELECT COUNT(*) FROM old_posts").fetchone()[0]
            wa_pending = conn.execute("SELECT COUNT(*) FROM whatsapp_messages WHERE status = 'pending'").fetchone()[0]

        by_status: Dict[str, int] = {}
        by_platform: Dict[str, int] = {}
        shared_links_count = 0
        for e in engs:
            by_status[e["status"]] = by_status.get(e["status"], 0) + 1
            by_platform[e["platform"]] = by_platform.get(e["platform"], 0) + 1
            if e["should_share_link"] and e["status"] in ("approved", "sent"):
                shared_links_count += 1

        company_reports = []
        for c in companies:
            cid = c["id"]
            c_engs = [e for e in engs if e["company_id"] == cid]
            c_accts = [a for a in accounts if a["company_id"] == cid]
            c_comms = [m for m in communities if m["company_id"] == cid]
            c_prods = self.list_products(cid)
            c_lessons = self.list_learnings(cid, limit=10)
            c_posts = [dp for dp in daily_posts if dp["company_id"] == cid]
            company_reports.append({
                "company": c,
                "products_count": len(c_prods),
                "accounts_count": len(c_accts),
                "communities_count": len(c_comms),
                "projects_count": len(self.list_projects(cid)),
                "search_insights_count": len(self.list_search_insights(cid, limit=500)),
                "old_posts_count": len(self.list_old_posts(cid, limit=500)),
                "draft_posts": sum(1 for dp in c_posts if dp["status"] == "draft"),
                "published_posts": sum(1 for dp in c_posts if dp["status"] == "published"),
                "total_conversations": len(c_engs),
                "pending_replies": sum(1 for e in c_engs if e["status"] == "pending_approval"),
                "approved_or_sent": sum(1 for e in c_engs if e["status"] in ("approved", "sent")),
                "shared_links": sum(1 for e in c_engs if e["should_share_link"] and e["status"] in ("approved", "sent")),
                "learnings_count": len(c_lessons),
            })

        return {
            "totals": {
                "companies": len(companies),
                "active_agents": sum(1 for c in companies if c["agent_status"] == "active"),
                "connected_accounts": len(accounts),
                "joined_communities": len(communities),
                "projects_count": projects_count,
                "search_insights_count": insights_count,
                "old_posts_count": old_posts_count,
                "daily_posts_total": len(daily_posts),
                "draft_posts": sum(1 for dp in daily_posts if dp["status"] == "draft"),
                "published_posts": sum(1 for dp in daily_posts if dp["status"] == "published"),
                "whatsapp_pending": wa_pending,
                "total_conversations": len(engs),
                "pending_replies": by_status.get("pending_approval", 0),
                "successful_engagements": by_status.get("approved", 0) + by_status.get("sent", 0),
                "shared_product_links": shared_links_count,
                "self_improvement_lessons": learnings_count,
            },
            "by_status": by_status,
            "by_platform": by_platform,
            "company_reports": company_reports,
        }
