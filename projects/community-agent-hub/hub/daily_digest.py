"""CLI entrypoint for scheduled daily analysis, inbox sync & safe social publishing."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from .one_click import run_full_daily_cycle
from .seed import seed_if_empty
from .store import HubStore


def _default_hermes_home() -> str:
    env_home = os.environ.get("HERMES_HOME", "").strip()
    if env_home:
        return env_home
    candidate = Path(__file__).resolve().parents[3] / "data"
    return str(candidate) if candidate.is_dir() else r"D:\hermesagent\data"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run full daily cycle (inbox sync, analysis, drafts, watchdog).")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--hermes-home", default=_default_hermes_home())
    parser.add_argument("--company-id", default="", help="Optional single company_id to process")
    parser.add_argument("--project-id", type=int, default=None, help="Optional single project_id to process")
    parser.add_argument("--auto-publish", action="store_true", help="Publish only official_api accounts with auto_publish=1")
    parser.add_argument("--no-llm", action="store_true", help="Use deterministic templates instead of OpenRouter LLM")
    parser.add_argument("--no-websites", action="store_true", help="Skip live HTTP website snapshot sync")
    args = parser.parse_args()

    store = HubStore(Path(args.root))
    seed_if_empty(store)
    res = run_full_daily_cycle(
        store,
        hermes_home=Path(args.hermes_home),
        company_id=args.company_id or None,
        project_id=args.project_id,
        allow_auto_publish=args.auto_publish,
        use_llm=not args.no_llm,
        sync_websites=not args.no_websites,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
