"""
scripts/writer/run_writer.py — Phase 3 CLI entrypoint.

Usage:
    python run_writer.py                                          # all briefs
    python run_writer.py --week week-10_2026-03-07
    python run_writer.py --week week-10_2026-03-07 --brief 75_ai-website-prompts.md
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import config
import lib.logger as log
from scripts.writer.script_engine import generate_script


def main() -> None:
    parser = argparse.ArgumentParser(description="Nova Phase 3 — Writer")
    parser.add_argument("--week", metavar="FOLDER_NAME", help="e.g. week-10_2026-03-07")
    parser.add_argument("--brief", metavar="FILENAME", help="e.g. 75_ai-website-prompts.md")
    parser.add_argument("--skip-timing", action="store_true", help="Disable timed scene calculation")
    args = parser.parse_args()

    log.info("=== Phase 3: Writer starting ===")

    # 1. Load analyzed briefs — fail fast if Phase 2 hasn't run
    if not config.ANALYZED_BRIEFS.exists():
        log.error(
            "analyzed_briefs.json not found — run Phase 2 (run_analyzer.py) first",
            path=str(config.ANALYZED_BRIEFS),
        )
        sys.exit(1)

    try:
        briefs: list[dict] = json.loads(
            config.ANALYZED_BRIEFS.read_text(encoding="utf-8")
        )
    except Exception as exc:
        log.error("Failed to load analyzed_briefs.json", error=str(exc))
        sys.exit(1)

    if not briefs:
        log.warning("analyzed_briefs.json is empty — nothing to write (no-op)")
        config.GENERATED_SCRIPTS.write_text("[]", encoding="utf-8")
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

    # 3. Generate script for each brief
    generated: list[dict] = []
    failed = 0
    skipped = 0
    DEPTH_THRESHOLD = 50

    for i, brief in enumerate(briefs):
        filename = brief.get("brief_filename", f"brief_{i}")

        # Skip briefs that lack enough substance to write a real script
        content_depth_score = brief.get("content_depth_score", 100)
        if content_depth_score < DEPTH_THRESHOLD:
            log.warning(
                "Skipping brief — insufficient content depth",
                filename=filename,
                content_depth_score=content_depth_score,
                viability_notes=brief.get("viability_notes", ""),
            )
            skipped += 1
            continue

        try:
            result = generate_script(brief, skip_timing=args.skip_timing)
            generated.append(result)
            log.info(
                "Generated script",
                filename=filename,
                actual_word_count=result["script"]["actual_word_count"],
                target_word_count=result["script"]["target_word_count"],
                best_hook=result["best_hook"],
            )
        except Exception as exc:
            log.error("Failed to generate script — skipping", filename=filename, error=str(exc))
            failed += 1

        # Rate limit: 2s delay between briefs (skip after last)
        if i < len(briefs) - 1:
            time.sleep(2)

    # 4. Save output
    config.WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    config.GENERATED_SCRIPTS.write_text(
        json.dumps(generated, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    log.info(
        "Phase 3 complete",
        generated=len(generated),
        skipped=skipped,
        failed=failed,
        output=str(config.GENERATED_SCRIPTS),
    )


if __name__ == "__main__":
    main()
