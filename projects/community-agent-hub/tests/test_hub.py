"""Automated unit and HTTP API tests for Multi-Company Community Engagement Hub."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hub.api_actions import (
    approve_or_publish_post,
    get_company_knowledge,
    import_company_data,
    run_daily_generation,
    run_one_click_all,
)
from hub.auto_sync import bulk_import_bundle, sync_inbox_folders
from hub.daily_analyzer import analyze_company_opportunities
from hub.data_ingestor import (
    import_old_posts_data,
    import_projects_data,
    import_search_console_data,
    sync_website_snapshot,
)
from hub.matcher import _call_gemini_chat, _load_hermes_model_settings, analyze_and_draft
from hub.one_click import batch_publish_safe_posts, run_full_daily_cycle
from hub.platforms import get_platform
from hub.post_generator import generate_daily_posts_for_company
from hub.publisher import publish_daily_post, send_whatsapp_cloud_reply
from hub.quality_guard import humanize_and_lint_post
from hub.self_improve import record_engagement_feedback, teach_company_agent
from hub.server import create_server
from hub.store import ComplianceViolationError, CrossCompanyViolationError, HubStore
from hub.watchdog import audit_system_health
from hub.whatsapp_hub import approve_and_send_whatsapp, handle_inbound_webhook


class CommunityHubTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.store = HubStore(self.root)

        self.comp_a = self.store.create_company(
            company_id="alpha-pay",
            name="AlphaPay",
            website="https://alphapay.example",
            tagline="gst invoice, pdf billing, recurring api",
            profile_summary="Automated GST invoice and SaaS billing API.",
            brand_voice="concise, developer-first",
        )
        self.prod_a = self.store.add_product(
            company_id="alpha-pay",
            name="AlphaInvoice API",
            url="https://alphapay.example/invoice",
            description="Generate GST compliant PDF invoices via REST API.",
            features="REST API, webhooks, PDF export",
            keywords="invoice, pdf invoice, gst billing, receipt api",
        )
        self.acct_a = self.store.add_account(
            company_id="alpha-pay",
            platform="reddit",
            account_handle="u/alphapay_dev",
            auth_mode="manual_assist",
        )

        self.comp_b = self.store.create_company(
            company_id="beta-seo",
            name="BetaSEO",
            website="https://betaseo.example",
            tagline="youtube seo, keyword clustering, title audit",
            profile_summary="Creator SEO and YouTube keyword analyzer.",
            brand_voice="friendly, creator-focused",
        )
        self.prod_b = self.store.add_product(
            company_id="beta-seo",
            name="TubeRanker Pro",
            url="https://betaseo.example/tuberanker",
            description="YouTube keyword research and title CTR optimizer.",
            features="YouTube tags, SERP gap audit",
            keywords="youtube seo, video tags, keyword research, ranking",
        )
        self.acct_b = self.store.add_account(
            company_id="beta-seo",
            platform="youtube",
            account_handle="@BetaSEO",
            auth_mode="manual_assist",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_cross_company_account_blocked(self) -> None:
        with self.assertRaises(CrossCompanyViolationError):
            self.store.resolve_company_account("beta-seo", "reddit", account_id=self.acct_a["id"])

    def test_platform_compliance_blocks_unofficial_automation(self) -> None:
        with self.assertRaises(ComplianceViolationError):
            self.store.add_account(
                company_id="alpha-pay",
                platform="facebook",
                account_handle="AlphaPay FB",
                auth_mode="official_api",
            )

    def test_smart_matching_and_no_match_skip(self) -> None:
        irrelevant = analyze_and_draft(
            self.store,
            platform="reddit",
            community_name="r/gardening",
            thread_title="Best soil mix for indoor tomatoes?",
            inbound_message="Looking for potting mix advice for balcony tomatoes.",
            use_llm=False,
        )
        self.assertFalse(irrelevant["matched"])

        match = analyze_and_draft(
            self.store,
            platform="reddit",
            community_name="r/SaaS",
            thread_title="Need a REST API for GST PDF invoices",
            inbound_message="Can someone recommend a simple PDF invoice generator API?",
            thread_url="https://reddit.com/r/SaaS/comments/123",
            use_llm=False,
        )
        self.assertTrue(match["matched"])
        self.assertEqual(match["matched_company"]["id"], "alpha-pay")
        self.assertEqual(match["matched_product"]["name"], "AlphaInvoice API")
        self.assertEqual(match["assigned_account"]["id"], self.acct_a["id"])
        self.assertTrue(match["engagement"]["should_share_link"])
        self.assertIn("alphapay.example/invoice", match["engagement"]["draft_reply"])

        # Anti-spam deduplication guard on same thread
        with self.assertRaises(ComplianceViolationError):
            analyze_and_draft(
                self.store,
                platform="reddit",
                community_name="r/SaaS",
                thread_title="Need a REST API for GST PDF invoices",
                inbound_message="Can someone recommend a simple PDF invoice generator API?",
                thread_url="https://reddit.com/r/SaaS/comments/123",
                use_llm=False,
            )

    def test_isolated_self_improvement_lessons(self) -> None:
        teach_company_agent(
            self.store,
            company_id="alpha-pay",
            teaching="Mention Python SDK snippet before sharing link.",
        )
        match = analyze_and_draft(
            self.store,
            platform="reddit",
            community_name="r/python",
            thread_title="Best PDF invoice API?",
            inbound_message="How to generate GST invoice PDFs in Python?",
            use_llm=False,
        )
        eng = match["engagement"]
        updated = self.store.approve_engagement(eng["id"], edited_reply="Use our Python SDK guide first, then check AlphaInvoice API.")
        record_engagement_feedback(
            self.store,
            engagement=eng,
            decision="approved",
            edited_reply=updated["final_reply"],
        )

        alpha_lessons = self.store.list_learnings("alpha-pay")
        beta_lessons = self.store.list_learnings("beta-seo")
        self.assertEqual(len(alpha_lessons), 2)
        self.assertEqual(len(beta_lessons), 0)
        lessons_md = (self.root / "companies" / "alpha-pay" / "memory" / "lessons.md").read_text(encoding="utf-8")
        self.assertIn("Python SDK snippet", lessons_md)

    def test_trustpilot_removed_and_platform_compliance_rules(self) -> None:
        with self.assertRaises(ValueError):
            get_platform("trustpilot")

        # Facebook Page allows official_api, whereas Quora & Medium forbid auto-publish
        fb_page = self.store.add_account(
            company_id="alpha-pay",
            platform="facebook_page",
            account_handle="AlphaPay Page",
            auth_mode="official_api",
            credential_env_var="ALPHA_FB_TOKEN",
            target_identifier="11223344",
            auto_publish=True,
        )
        self.assertEqual(fb_page["auth_mode"], "official_api")
        for blocked_plat in ("quora", "medium", "facebook"):
            with self.assertRaises(ComplianceViolationError):
                self.store.add_account(
                    company_id="alpha-pay",
                    platform=blocked_plat,
                    account_handle="handle",
                    auth_mode="official_api",
                )
        with self.assertRaises(ComplianceViolationError):
            self.store.add_account(
                company_id="alpha-pay",
                platform="quora",
                account_handle="AlphaQuora",
                auth_mode="manual_assist",
                auto_publish=True,
            )

    def test_master_data_ingestion_dedupe_and_daily_analyzer(self) -> None:
        gsc_csv = (
            "Top queries,Clicks,Impressions,CTR,Position,Page\n"
            "gst invoice api india,12,1800,0.67%,9.4,https://alphapay.example/invoice\n"
            "already covered billing guide,40,900,4.4%,3.1,https://alphapay.example/old\n"
        )
        bing_csv = "Query,Impressions,Clicks,Avg. CTR,Avg. Position\nautomated pdf billing,650,5,0.77%,12.0\n"
        projects_csv = (
            "title,client_domain,summary,tech_stack,outcomes,keywords\n"
            "SaaS GST Billing Rollout,FinTech,Automated 50k monthly PDFs,Python/FastAPI,Saved 80 hours/mo,gst invoice,pdf billing\n"
        )
        old_posts_csv = (
            "platform,title,published_url,published_at\n"
            "linkedin,Already Covered Billing Guide: lessons from SaaS GST Billing Rollout,https://linkedin.com/1,2026-11-10\n"
        )

        self.assertEqual(import_search_console_data(self.store, company_id="alpha-pay", source="gsc", raw_text=gsc_csv)["imported"], 2)
        self.assertEqual(import_search_console_data(self.store, company_id="alpha-pay", source="bing", raw_text=bing_csv)["imported"], 1)
        self.assertEqual(import_projects_data(self.store, company_id="alpha-pay", raw_text=projects_csv)["imported"], 1)
        self.assertEqual(import_old_posts_data(self.store, company_id="alpha-pay", raw_text=old_posts_csv)["imported"], 1)
        snap = sync_website_snapshot(
            self.store,
            company_id="alpha-pay",
            html_override="<html><head><title>AlphaPay</title></head><body><h1>GST Billing API</h1></body></html>",
        )
        self.assertEqual(snap["title"], "AlphaPay")

        # Strict isolation: beta-seo sees zero alpha-pay insights/projects
        self.assertEqual(len(self.store.list_search_insights("beta-seo")), 0)
        self.assertEqual(len(self.store.list_projects("beta-seo")), 0)

        opps = analyze_company_opportunities(self.store, company_id="alpha-pay", max_topics=5)
        self.assertGreaterEqual(len(opps), 2)
        topics_joined = " | ".join(o["topic"].lower() for o in opps)
        self.assertIn("gst invoice api india", topics_joined)
        self.assertNotIn("already covered billing guide", topics_joined)

    def test_daily_post_generation_rate_limit_and_mocked_official_publish(self) -> None:
        (self.root / ".env").write_text("ALPHA_DEVTO_KEY=secret_devto_123\nALPHA_WA_TOKEN=secret_wa_456\n", encoding="utf-8")
        dev_acct = self.store.add_account(
            company_id="alpha-pay",
            platform="dev_to",
            account_handle="alphapay_dev",
            auth_mode="official_api",
            credential_env_var="ALPHA_DEVTO_KEY",
            daily_post_cap=1,
            auto_publish=True,
        )
        self.store.add_account(
            company_id="alpha-pay",
            platform="quora",
            account_handle="AlphaPay Quora",
            auth_mode="manual_assist",
        )
        wa_acct = self.store.add_account(
            company_id="alpha-pay",
            platform="whatsapp",
            account_handle="+919999900000",
            auth_mode="official_api",
            credential_env_var="ALPHA_WA_TOKEN",
            target_identifier="987654321",
        )

        res = generate_daily_posts_for_company(
            self.store,
            company_id="alpha-pay",
            platforms=["dev_to", "quora", "linkedin"],
            scheduled_date="2026-12-14",
            hermes_home=self.root,
            use_llm=False,
            allow_auto_publish=False,
        )
        self.assertEqual(res["created_count"], 3)
        posts_by_plat = {p["platform"]: p for p in res["posts"]}
        self.assertEqual(posts_by_plat["quora"]["compliance_mode"], "manual_assist")

        # Mocked official publish for Dev.to succeeds and logs into old_posts
        captured = []
        def fake_transport(url, headers, payload):
            captured.append((url, headers, payload))
            return {"id": "999", "url": "https://dev.to/alphapay/post-999"}

        published = publish_daily_post(
            self.store,
            post_id=posts_by_plat["dev_to"]["id"],
            hermes_home=self.root,
            transport=fake_transport,
        )
        self.assertEqual(published["status"], "published")
        self.assertEqual(captured[0][1]["api-key"], "secret_devto_123")
        self.assertTrue(any(op["published_url"] == "https://dev.to/alphapay/post-999" for op in self.store.list_old_posts("alpha-pay")))

        # Anti-ban rate limit blocks a 2nd Dev.to post on the same day
        with self.assertRaises(ComplianceViolationError):
            self.store.create_daily_post(
                company_id="alpha-pay",
                account_id=dev_acct["id"],
                platform="dev_to",
                scheduled_date="2026-12-14",
                topic="Second post same day",
                title="Second post same day",
                body="Should be blocked by daily cap",
            )

        # Manual-assist Quora post cannot be auto-published
        with self.assertRaises(ComplianceViolationError):
            publish_daily_post(self.store, post_id=posts_by_plat["quora"]["id"], hermes_home=self.root, transport=fake_transport)

        # WhatsApp Cloud API reply uses ONLY alpha-pay's token and Phone Number ID
        wa_resp = send_whatsapp_cloud_reply(
            self.store,
            company_id="alpha-pay",
            account_id=wa_acct["id"],
            to_phone="+919876543210",
            message_text="Thanks for reaching out to AlphaPay!",
            hermes_home=self.root,
            transport=fake_transport,
        )
        self.assertEqual(wa_resp["id"], "999")
        self.assertIn("/987654321/messages", captured[1][0])

        # Shared API actions helper works end-to-end without sockets
        import_company_data(self.store, "beta-seo", "projects", {"rows": [{"title": "YouTube CTR Lift", "keywords": "youtube seo"}]})
        know = get_company_knowledge(self.store, "beta-seo")
        self.assertEqual(len(know["projects"]), 1)
        gen = run_daily_generation(self.store, self.root, {"company_id": "beta-seo", "platforms": ["pinterest"], "use_llm": False})
        self.assertEqual(gen["created_count"], 1)
        pid = gen["posts"][0]["id"]
        app_res = approve_or_publish_post(self.store, self.root, pid, {"title": "Edited Pin", "mark_published": True})
        self.assertEqual(app_res["post"]["status"], "published")

    def test_per_project_isolation_inbox_sync_and_one_click_cycle(self) -> None:
        (self.root / ".env").write_text("GAMMA_DEVTO=devto_tok_777\n", encoding="utf-8")
        bulk = bulk_import_bundle(
            self.store,
            {
                "companies": [
                    {
                        "company_id": "gamma-it",
                        "name": "Gamma IT Corp",
                        "website": "https://gamma.invalid",
                        "projects": [
                            {"title": "ERP Cloud", "tech_stack": "Python", "keywords": "erp cloud, gst"},
                            {"title": "Mobile POS", "tech_stack": "Flutter", "keywords": "mobile pos, retail"},
                        ],
                        "accounts": [
                            {
                                "platform": "dev_to",
                                "account_handle": "gamma_erp",
                                "project_title": "ERP Cloud",
                                "auth_mode": "official_api",
                                "credential_env_var": "GAMMA_DEVTO",
                                "auto_publish": False,
                            },
                            {
                                "platform": "quora",
                                "account_handle": "Gamma Quora",
                                "project_title": "Mobile POS",
                                "auth_mode": "manual_assist",
                            },
                        ],
                    }
                ]
            },
        )
        self.assertEqual(bulk["created_companies"], 1)
        self.assertEqual(bulk["created_projects"], 2)
        self.assertEqual(bulk["created_accounts"], 2)

        projs = {p["title"]: p for p in self.store.list_projects("gamma-it")}
        erp_id = projs["ERP Cloud"]["id"]
        pos_id = projs["Mobile POS"]["id"]

        # Drop project-specific GSC CSV into ERP Cloud's isolated inbox
        erp_inbox = self.root / "companies" / "gamma-it" / "projects" / "erp-cloud" / "inbox"
        (erp_inbox / "gsc.csv").write_text("Query,Impressions,Clicks,CTR,Position\nerp cloud india,1200,10,0.8%,8.0\n", encoding="utf-8")
        pos_inbox = self.root / "companies" / "gamma-it" / "projects" / "mobile-pos" / "inbox"
        (pos_inbox / "old_posts.csv").write_text("platform,title\nquora,Case study breakdown: Mobile POS\n", encoding="utf-8")

        cycle = run_full_daily_cycle(
            self.store,
            hermes_home=self.root,
            company_id="gamma-it",
            use_llm=False,
            sync_websites=False,
        )
        self.assertEqual(cycle["inbox_sync"]["files_processed"], 2)
        self.assertGreaterEqual(cycle["total_created"], 2)
        self.assertEqual(len(self.store.list_search_insights("gamma-it", project_id=erp_id)), 1)
        self.assertEqual(len(self.store.list_search_insights("gamma-it", project_id=pos_id)), 0)
        self.assertTrue((erp_inbox / "processed").is_dir())

        erp_posts = self.store.list_daily_posts(company_id="gamma-it", project_id=erp_id)
        pos_posts = self.store.list_daily_posts(company_id="gamma-it", project_id=pos_id)
        self.assertTrue(all(p["project_id"] == erp_id for p in erp_posts))
        self.assertTrue(all(p["project_id"] == pos_id for p in pos_posts))

        # Batch publish safe API posts only publishes official_api posts
        captured = []
        batch = batch_publish_safe_posts(
            self.store,
            hermes_home=self.root,
            company_id="gamma-it",
            transport=lambda u, h, p: captured.append((u, h, p)) or {"id": "77", "url": "https://dev.to/gamma/77"},
        )
        self.assertEqual(batch["published_count"], 1)
        self.assertEqual(captured[0][1]["api-key"], "devto_tok_777")

        # One-click helper via api_actions runs cleanly
        oc = run_one_click_all(self.store, self.root, {"company_id": "gamma-it", "project_id": pos_id, "use_llm": False, "sync_websites": False})
        self.assertIn("run", oc)

    def test_quality_guard_whatsapp_receptionist_and_watchdog(self) -> None:
        linted = humanize_and_lint_post(
            "dev_to",
            "Delve into a game-changer ERP",
            "In today's fast-paced digital world, let's delve into seamless ERP workflows.",
            "#erp, #saas, #erp, #python, #cloud, #extra",
        )
        self.assertNotIn("delve", linted["body"].lower())
        self.assertNotIn("game-changer", linted["title"].lower())
        self.assertEqual(len(linted["hashtags"].split(",")), 4)

        (self.root / ".env").write_text("ALPHA_WA_KEY=wa_secret_99\n", encoding="utf-8")
        self.store.add_project(
            company_id="alpha-pay",
            title="AI Invoice Bot",
            keywords="ai, chatbot, invoice, automation",
            summary="Automated WhatsApp invoice assistant",
        )
        self.store.add_account(
            company_id="alpha-pay",
            platform="whatsapp",
            account_handle="+919999988888",
            auth_mode="official_api",
            credential_env_var="ALPHA_WA_KEY",
            target_identifier="PNID_ALPHA_1",
        )
        # Account with missing token to trigger watchdog warning
        self.store.add_account(
            company_id="beta-seo",
            platform="pinterest",
            account_handle="@betapins",
            auth_mode="official_api",
            credential_env_var="MISSING_PINTEREST_ENV",
            target_identifier="",
        )

        meta_payload = {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "metadata": {"phone_number_id": "PNID_ALPHA_1"},
                                "contacts": [{"wa_id": "919876500001", "profile": {"name": "Amit"}}],
                                "messages": [{"id": "wamid.1", "from": "919876500001", "type": "text", "text": {"body": "Need an AI chatbot for automated invoice workflow"}}],
                            }
                        }
                    ]
                }
            ]
        }
        inbound = handle_inbound_webhook(self.store, meta_payload, hermes_home=self.root, use_llm=False)
        self.assertEqual(inbound["processed"], 1)
        msg = inbound["messages"][0]
        self.assertEqual(msg["company_id"], "alpha-pay")
        self.assertEqual(msg["lead_category"], "AI/Automation")
        self.assertIsNotNone(msg["project_id"])

        sent_calls = []
        sent_row = approve_and_send_whatsapp(
            self.store,
            msg_id=msg["id"],
            hermes_home=self.root,
            edited_reply="Hi Amit, we can deploy AI Invoice Bot for your workflow!",
            send_api=True,
            transport=lambda u, h, p: sent_calls.append((u, h, p)) or {"messages": [{"id": "wamid.out.1"}]},
        )
        self.assertEqual(sent_row["status"], "replied")
        self.assertIn("PNID_ALPHA_1/messages", sent_calls[0][0])

        health = audit_system_health(self.store, hermes_home=self.root)
        self.assertGreaterEqual(health["warning_accounts"], 1)
        self.assertTrue(any("MISSING_PINTEREST_ENV" in ";".join(i["issues"]) for i in health["issues"]))
        ov = self.store.get_overview()
        self.assertIn("whatsapp_pending", ov["totals"])

    def test_gemini_llm_integration_and_watchdog(self) -> None:
        (self.root / ".env").write_text("GEMINI_API_KEY=AQ.test_gemini_key_123\n", encoding="utf-8")
        (self.root / "config.yaml").write_text("model:\n  default: \"gemini-2.5-flash\"\n  provider: \"gemini\"\n", encoding="utf-8")
        or_key, gem_key, model, provider = _load_hermes_model_settings(self.root)
        self.assertEqual(or_key, "")
        self.assertEqual(gem_key, "AQ.test_gemini_key_123")
        self.assertEqual(model, "gemini-2.5-flash")
        self.assertEqual(provider, "gemini")

        seen = []
        reply = _call_gemini_chat(
            api_key=gem_key,
            model=model,
            system_prompt="Be concise",
            user_prompt="Say hello",
            hermes_home=self.root,
            transport=lambda u, h, p: seen.append((u, h, p)) or {"candidates": [{"content": {"parts": [{"text": "Hello from Gemini!"}]}}]},
        )
        self.assertEqual(reply, "Hello from Gemini!")
        self.assertEqual(seen[0][1]["x-goog-api-key"], "AQ.test_gemini_key_123")
        self.assertIn("gemini-2.5-flash:generateContent", seen[0][0])

        health = audit_system_health(self.store, hermes_home=self.root)
        self.assertTrue(health["llm_configured"])
        self.assertIn("gemini", health["llm_providers"])

    def test_http_api_end_to_end(self) -> None:
        srv = create_server("127.0.0.1", 0, root_dir=self.root, hermes_home=self.root)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/overview") as resp:
                self.assertEqual(resp.status, 200)
                ov = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(ov["totals"]["companies"], 2)

            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/analyze",
                data=json.dumps({
                    "platform": "youtube",
                    "community_name": "Creator Growth Live",
                    "thread_title": "How to do YouTube SEO and pick video tags?",
                    "inbound_message": "What tool helps with keyword research and ranking?",
                    "use_llm": False,
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(data["matched"])
                self.assertEqual(data["matched_company"]["id"], "beta-seo")
                eid = data["engagement"]["id"]

            req_app = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/engagements/{eid}/approve",
                data=json.dumps({"edited_reply": "Focus on search intent first, then test Rank tags with TubeRanker Pro."}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_app) as resp:
                approved = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(approved["engagement"]["status"], "approved")
                self.assertEqual(approved["learning"]["company_id"], "beta-seo")
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
