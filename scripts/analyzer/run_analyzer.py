"""
scripts/analyzer/run_analyzer.py — Phase 2 CLI entrypoint.

Usage:
    python run_analyzer.py                                          # all briefs
    python run_analyzer.py --week week-10_2026-03-07
    python run_analyzer.py --week week-10_2026-03-07 --brief 75_ai-website-prompts.md
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import config
import lib.logger as log
from scripts.analyzer.score_brief import analyze_brief


def main() -> None:
    parser = argparse.ArgumentParser(description="Nova Phase 2 — Analyzer")
    parser.add_argument("--week", metavar="FOLDER_NAME", help="e.g. week-10_2026-03-07")
    parser.add_argument("--brief", metavar="FILENAME", help="e.g. 75_ai-website-prompts.md")
    args = parser.parse_args()

    log.info("=== Phase 2: Analyzer starting ===")

    # 1. Load ingested briefs — fail fast if Phase 1 hasn't run
    if not config.INGESTED_BRIEFS.exists():
        log.error(
            "ingested_briefs.json not found — run Phase 1 (run_ingestor.py) first",
            path=str(config.INGESTED_BRIEFS),
        )
        sys.exit(1)

    try:
        briefs: list[dict] = json.loads(
            config.INGESTED_BRIEFS.read_text(encoding="utf-8")
        )
    except Exception as exc:
        log.error("Failed to load ingested_briefs.json", error=str(exc))
        sys.exit(1)

    if not briefs:
        log.warning("ingested_briefs.json is empty — nothing to analyze (all briefs already scripted)")
        config.ANALYZED_BRIEFS.write_text("[]", encoding="utf-8")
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

    # 3. Analyze each brief
    analyzed: list[dict] = []
    failed = 0

    for i, brief in enumerate(briefs):
        filename = brief.get("brief_filename", f"brief_{i}")
        try:
            result = analyze_brief(brief)
            analyzed.append(result)
            log.info(
                "Analyzed brief",
                filename=filename,
                virality_score=result["virality_score"],
                dominant_emotion=result["dominant_emotion"],
                content_depth_score=result["content_depth_score"],
            )
        except Exception as exc:
            log.error("Failed to analyze brief — skipping", filename=filename, error=str(exc))
            failed += 1

        # Rate limit: 2s delay between LLM calls (skip delay after last brief)
        if i < len(briefs) - 1:
            time.sleep(2)

    # 4. Save output
    config.WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    config.ANALYZED_BRIEFS.write_text(
        json.dumps(analyzed, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    log.info(
        "Phase 2 complete",
        analyzed=len(analyzed),
        failed=failed,
        output=str(config.ANALYZED_BRIEFS),
    )


if __name__ == "__main__":
    main()
