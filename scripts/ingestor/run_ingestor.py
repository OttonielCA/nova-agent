"""
scripts/ingestor/run_ingestor.py — Phase 1 CLI entrypoint.

Usage:
    python run_ingestor.py                          # most recent week, all briefs
    python run_ingestor.py --week week-10_2026-03-04
    python run_ingestor.py --week week-10_2026-03-04 --brief 75_ai-options-claude.md
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import config
import lib.logger as log
from scripts.ingestor.fetch_briefs import sync_repo, discover_week_folders, list_briefs
from scripts.ingestor.parse_brief import parse_brief


def _already_scripted(week_folder_name: str, brief_filepath: Path) -> bool:
    """Return True if a script already exists for this brief (dedup check)."""
    scripts_dir = config.NOVA_QUEUE_REPO_DIR / "nova-scripts" / week_folder_name
    if not scripts_dir.exists():
        return False
    stem = brief_filepath.stem
    return any(scripts_dir.glob(f"{stem}*"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Nova Phase 1 — Ingestor")
    parser.add_argument("--week", metavar="FOLDER_NAME", help="e.g. week-10_2026-03-04")
    parser.add_argument("--brief", metavar="FILENAME", help="e.g. 75_ai-options-claude.md")
    args = parser.parse_args()

    log.info("=== Phase 1: Ingestor starting ===")

    # 1. Sync repo — fail fast on error
    try:
        sync_repo()
    except Exception as exc:
        log.error("Git sync failed — aborting", error=str(exc))
        sys.exit(1)

    # 2. Determine target week folder
    week_folders = discover_week_folders()
    if not week_folders:
        log.error("No week folders found in pulse-briefs/")
        sys.exit(1)

    if args.week:
        matches = [f for f in week_folders if f.name == args.week]
        if not matches:
            log.error("Specified --week not found", week=args.week)
            sys.exit(1)
        target_week = matches[0]
    else:
        target_week = week_folders[-1]  # most recent

    week_folder_name = target_week.name
    log.info("Target week folder", week=week_folder_name)

    # 3. List briefs, filter by --brief if specified
    brief_files = list_briefs(target_week)
    if not brief_files:
        log.error("No .md files found in week folder", week=week_folder_name)
        sys.exit(1)

    if args.brief:
        brief_files = [f for f in brief_files if f.name == args.brief]
        if not brief_files:
            log.error("Specified --brief not found", brief=args.brief, week=week_folder_name)
            sys.exit(1)

    # 4. Process each brief
    ingested: list[dict] = []
    skipped = 0
    errors = 0

    for bf in brief_files:
        # Dedup check
        if _already_scripted(week_folder_name, bf):
            log.info("Skipping — already scripted", filename=bf.name)
            skipped += 1
            continue

        try:
            brief_dict = parse_brief(bf, week_folder_name)
            ingested.append(brief_dict)
        except Exception as exc:
            log.error("Failed to parse brief — skipping", filename=bf.name, error=str(exc))
            errors += 1
            continue

    # 5. Save output
    config.WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    config.INGESTED_BRIEFS.write_text(
        json.dumps(ingested, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    log.info(
        "Phase 1 complete",
        ingested=len(ingested),
        skipped=skipped,
        errors=errors,
        output=str(config.INGESTED_BRIEFS),
    )


if __name__ == "__main__":
    main()
