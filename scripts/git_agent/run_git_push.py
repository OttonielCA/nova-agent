"""
scripts/git_agent/run_git_push.py — Phase 6 CLI entrypoint.

Usage:
    python run_git_push.py
    python run_git_push.py --week week-10_2026-03-07
    python run_git_push.py --week week-10_2026-03-07 --brief 94_openai-hallucinations-inevitable.md
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import config
import lib.logger as log
from scripts.git_agent.git_pusher import push_briefs


def main() -> None:
    parser = argparse.ArgumentParser(description="Nova Phase 6 — Git Push")
    parser.add_argument("--week", metavar="FOLDER_NAME", help="e.g. week-10_2026-03-07")
    parser.add_argument("--brief", metavar="FILENAME", help="e.g. 94_openai-hallucinations-inevitable.md")
    args = parser.parse_args()

    log.info("=== Phase 6: Git Push starting ===")

    # 1. Load packaged scripts — fail fast if Phase 4 hasn't run
    if not config.PACKAGED_SCRIPTS.exists():
        log.error(
            "packaged_scripts.json not found — run Phase 4 (run_packager.py) first",
            path=str(config.PACKAGED_SCRIPTS),
        )
        sys.exit(1)

    try:
        briefs: list[dict] = json.loads(
            config.PACKAGED_SCRIPTS.read_text(encoding="utf-8")
        )
    except Exception as exc:
        log.error("Failed to load packaged_scripts.json", error=str(exc))
        sys.exit(1)

    if not briefs:
        log.error("packaged_scripts.json is empty — nothing to push")
        sys.exit(1)

    log.info("Loaded briefs", count=len(briefs))

    # 2. Apply filters
    if args.week:
        briefs = [b for b in briefs if b.get("week_folder") == args.week]
        if not briefs:
            log.error("No briefs found for specified --week", week=args.week)
            sys.exit(1)
        log.info("Filtered by week", week=args.week, count=len(briefs))

    if args.brief:
        briefs = [b for b in briefs if b.get("brief_filename") == args.brief]
        if not briefs:
            log.error("No briefs found for specified --brief", brief=args.brief)
            sys.exit(1)
        log.info("Filtered by brief", brief=args.brief, count=len(briefs))

    # 3. Verify rendered files exist in output-queue — warn and skip missing
    ready: list[dict] = []
    for brief in briefs:
        filename = brief.get("brief_filename", "")
        rendered_path = config.OUTPUT_QUEUE_DIR / filename
        if not rendered_path.exists():
            log.warning(
                "Rendered file not found — skipping (run Phase 5 renderer first)",
                filename=filename,
                expected_path=str(rendered_path),
            )
        else:
            ready.append(brief)

    if not ready:
        log.error("No rendered files found in output-queue — nothing to push")
        sys.exit(1)

    log.info("Briefs ready to push", count=len(ready))

    # 4. Push
    pushed, failed = push_briefs(ready)

    log.info("Phase 6 complete", pushed=pushed, failed=failed)


if __name__ == "__main__":
    main()
