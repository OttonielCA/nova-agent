"""
scripts/packager/run_packager.py — Phase 4 CLI entrypoint.

Usage:
    python run_packager.py
    python run_packager.py --week week-10_2026-03-07
    python run_packager.py --week week-10_2026-03-07 --brief 94_openai-hallucinations-inevitable.md
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import config
import lib.logger as log
from scripts.packager.metadata_builder import generate_metadata


def main() -> None:
    parser = argparse.ArgumentParser(description="Nova Phase 4 — Packager")
    parser.add_argument("--week", metavar="FOLDER_NAME", help="e.g. week-10_2026-03-07")
    parser.add_argument("--brief", metavar="FILENAME", help="e.g. 94_openai-hallucinations-inevitable.md")
    args = parser.parse_args()

    log.info("=== Phase 4: Packager starting ===")

    # 1. Load generated scripts — fail fast if Phase 3 hasn't run
    if not config.GENERATED_SCRIPTS.exists():
        log.error(
            "generated_scripts.json not found — run Phase 3 (run_writer.py) first",
            path=str(config.GENERATED_SCRIPTS),
        )
        sys.exit(1)

    try:
        briefs: list[dict] = json.loads(
            config.GENERATED_SCRIPTS.read_text(encoding="utf-8")
        )
    except Exception as exc:
        log.error("Failed to load generated_scripts.json", error=str(exc))
        sys.exit(1)

    if not briefs:
        log.warning("generated_scripts.json is empty — nothing to package (no-op)")
        config.PACKAGED_SCRIPTS.write_text("[]", encoding="utf-8")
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

    # 3. Generate metadata for each brief
    packaged: list[dict] = []
    failed = 0

    for i, brief in enumerate(briefs):
        filename = brief.get("brief_filename", f"brief_{i}")

        try:
            result = generate_metadata(brief)
            packaged.append(result)
            platforms = result["platforms"]
            log.info(
                "Packaged brief",
                filename=filename,
                tiktok_title=platforms["tiktok"]["title"],
                youtube_title=platforms["youtube"]["title"],
            )
        except Exception as exc:
            log.error("Failed to package brief — skipping", filename=filename, error=str(exc))
            failed += 1

        # Rate limit: 2s delay between briefs (skip after last)
        if i < len(briefs) - 1:
            time.sleep(2)

    # 4. Save output
    config.WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    config.PACKAGED_SCRIPTS.write_text(
        json.dumps(packaged, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    log.info(
        "Phase 4 complete",
        packaged=len(packaged),
        failed=failed,
        output=str(config.PACKAGED_SCRIPTS),
    )


if __name__ == "__main__":
    main()
