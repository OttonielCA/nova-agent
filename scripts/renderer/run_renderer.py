"""
scripts/renderer/run_renderer.py — Phase 5 CLI entrypoint.

Usage:
    python run_renderer.py
    python run_renderer.py --week week-10_2026-03-07
    python run_renderer.py --week week-10_2026-03-07 --brief 94_openai-hallucinations-inevitable.md
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import config
import lib.logger as log
from scripts.renderer.md_renderer import render


def main() -> None:
    parser = argparse.ArgumentParser(description="Nova Phase 5 — Renderer")
    parser.add_argument("--week", metavar="FOLDER_NAME", help="e.g. week-10_2026-03-07")
    parser.add_argument("--brief", metavar="FILENAME", help="e.g. 94_openai-hallucinations-inevitable.md")
    parser.add_argument("--skip-timing", action="store_true", help="Disable timed scene rendering")
    args = parser.parse_args()

    log.info("=== Phase 5: Renderer starting ===")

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
        log.warning("packaged_scripts.json is empty — nothing to render (no-op)")
        sys.exit(0)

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

    # 3. Ensure output directory exists
    config.OUTPUT_QUEUE_DIR.mkdir(parents=True, exist_ok=True)

    # 4. Render each brief
    rendered = 0
    failed = 0

    for i, brief in enumerate(briefs):
        filename = brief.get("brief_filename", f"brief_{i}.md")

        try:
            markdown = render(brief, skip_timing=args.skip_timing)
            output_path = config.OUTPUT_QUEUE_DIR / filename
            output_path.write_text(markdown, encoding="utf-8")
            rendered += 1
            log.info("Rendered brief", filename=filename, path=str(output_path))
        except Exception as exc:
            log.error("Failed to render brief — skipping", filename=filename, error=str(exc))
            failed += 1

    log.info("Phase 5 complete", rendered=rendered, failed=failed, output=str(config.OUTPUT_QUEUE_DIR))


if __name__ == "__main__":
    main()
