"""
nova.py — Nova pipeline orchestrator (Phase 8).
Runs all phases sequentially via subprocess, writes run_log.json after each phase.

Usage:
    python nova.py
    python nova.py --week week-10_2026-03-07
    python nova.py --week week-10_2026-03-07 --brief 94_openai-hallucinations-inevitable.md
    python nova.py --dry-run
    python nova.py --phase ingestor
    python nova.py --phase analyzer --week week-10_2026-03-07
"""

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import config
import lib.logger as log

ROOT_DIR = Path(__file__).parent

PHASES = [
    ("ingestor",       "scripts/ingestor/run_ingestor.py"),
    ("analyzer",       "scripts/analyzer/run_analyzer.py"),
    ("writer",         "scripts/writer/run_writer.py"),
    ("packager",       "scripts/packager/run_packager.py"),
    ("renderer",       "scripts/renderer/run_renderer.py"),
    ("git_push",       "scripts/git_agent/run_git_push.py"),
    ("discord_notify", "scripts/reporter/run_discord_notify.py"),
]

DRY_RUN_SKIP = {"git_push", "discord_notify"}

PHASE_NAMES = {name for name, _ in PHASES}


def run_phase(name: str, script: str, passthrough_args: list, timeout: int = 600) -> bool:
    """Run one phase via subprocess. Returns True on success, False after 3 failed attempts."""
    cmd = [sys.executable, str(ROOT_DIR / script)] + passthrough_args
    for attempt in range(1, 4):
        log.info("Running phase", phase=name, attempt=attempt)
        result = subprocess.run(cmd, timeout=timeout)
        if result.returncode == 0:
            return True
        log.error("Phase failed", phase=name, attempt=attempt, returncode=result.returncode)
        if attempt < 3:
            log.info("Retrying phase", phase=name, next_attempt=attempt + 1)
    return False


def write_run_log(data: dict) -> None:
    config.RUN_LOG.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def main() -> None:
    parser = argparse.ArgumentParser(description="Nova pipeline orchestrator")
    parser.add_argument("--week", metavar="FOLDER_NAME", help="Week folder to process")
    parser.add_argument("--brief", metavar="FILENAME", help="Single brief filename to process")
    parser.add_argument("--dry-run", action="store_true", help="Skip git_push and discord_notify")
    parser.add_argument("--skip-timing", action="store_true", help="Disable timed scene calculation and rendering")
    parser.add_argument(
        "--phase",
        metavar="NAME",
        choices=PHASE_NAMES,
        help=f"Run a single phase: {', '.join(n for n, _ in PHASES)}",
    )
    args = parser.parse_args()

    # Build passthrough args
    passthrough_args: list[str] = []
    if args.week:
        passthrough_args += ["--week", args.week]
    if args.brief:
        passthrough_args += ["--brief", args.brief]
    if args.skip_timing:
        passthrough_args += ["--skip-timing"]

    # Select phases to run
    if args.phase:
        selected_phases = [(name, script) for name, script in PHASES if name == args.phase]
    else:
        selected_phases = list(PHASES)

    # Init run log
    run_log: dict = {
        "status": "running",
        "start_time": _now_iso(),
        "end_time": None,
        "week": args.week,
        "brief": args.brief,
        "dry_run": args.dry_run,
        "phases": {},
    }
    write_run_log(run_log)

    log.info(
        "Nova run started",
        week=args.week,
        brief=args.brief,
        dry_run=args.dry_run,
        phase=args.phase,
    )

    for name, script in selected_phases:
        # Skip dry-run phases
        if args.dry_run and name in DRY_RUN_SKIP:
            log.info("Skipping phase (dry-run)", phase=name)
            run_log["phases"][name] = {"status": "skipped", "duration_sec": 0.0}
            write_run_log(run_log)
            continue

        phase_start = time.monotonic()
        success = run_phase(name, script, passthrough_args)
        duration = round(time.monotonic() - phase_start, 2)

        if success:
            run_log["phases"][name] = {"status": "complete", "duration_sec": duration}
            write_run_log(run_log)
            log.info("Phase complete", phase=name, duration_sec=duration)
        else:
            run_log["phases"][name] = {"status": "failed", "duration_sec": duration}
            run_log["status"] = "failed"
            run_log["end_time"] = _now_iso()
            write_run_log(run_log)
            log.error("Phase failed — aborting run", phase=name, duration_sec=duration)
            sys.exit(1)

    run_log["status"] = "complete"
    run_log["end_time"] = _now_iso()
    write_run_log(run_log)
    log.info("Nova run complete")


if __name__ == "__main__":
    main()
