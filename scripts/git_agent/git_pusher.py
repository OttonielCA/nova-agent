"""
scripts/git_agent/git_pusher.py — Phase 6 git operations.

Copies rendered .md files from output-queue into git-agents-sync-repo/nova-scripts/,
then commits and pushes to GitHub.
"""

import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import config
import lib.logger as log


def _git(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git"] + args,
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
    )


def _authenticated_remote() -> str:
    """Inject token into remote URL for push only — never stored in git config."""
    url = config.NOVA_REPO_URL  # https://github.com/OttonielCA/git-agents-sync.git
    return url.replace("https://", f"https://{config.GITHUB_TOKEN}@")


def push_briefs(briefs: list[dict]) -> tuple[int, int]:
    """
    Copy rendered .md files into git-agents-sync-repo/nova-scripts/ and push.
    Returns (pushed_count, failed_count).
    """
    repo_dir = config.NOVA_QUEUE_REPO_DIR

    # 1. Verify repo exists
    if not repo_dir.exists():
        log.error(
            "git-agents-sync-repo not found — run ingestor first",
            path=str(repo_dir),
        )
        return 0, len(briefs)

    # 2. Git pull to sync before writing
    try:
        result = _git(["pull"], cwd=repo_dir)
        log.info("git pull complete", stdout=result.stdout.strip())
    except subprocess.CalledProcessError as exc:
        log.error("git pull failed", stderr=exc.stderr.strip())
        return 0, len(briefs)

    # 3. Copy each brief's rendered file into nova-scripts/
    pushed = 0
    failed = 0
    weeks_pushed: set[str] = set()

    for brief in briefs:
        filename = brief.get("brief_filename", "")
        week_folder = brief.get("week_folder", "")

        source = config.OUTPUT_QUEUE_DIR / filename
        dest = repo_dir / "nova-scripts" / week_folder / filename

        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dest)
            pushed += 1
            weeks_pushed.add(week_folder)
            log.info("Copied script to repo", filename=filename, dest=str(dest))
        except Exception as exc:
            log.error("Failed to copy script — skipping", filename=filename, error=str(exc))
            failed += 1

    # 4. Nothing copied — don't commit
    if pushed == 0:
        log.warning("No scripts copied — skipping commit", failed=failed)
        return 0, failed

    # 5. Stage nova-scripts/
    try:
        _git(["add", "nova-scripts/"], cwd=repo_dir)
        log.debug("git add nova-scripts/ complete")
    except subprocess.CalledProcessError as exc:
        log.error("git add failed", stderr=exc.stderr.strip())
        return 0, failed + pushed

    # 6. Commit
    weeks_str = ", ".join(sorted(weeks_pushed))
    commit_msg = f"nova: add {pushed} scripts [{weeks_str}]"
    try:
        _git(["commit", "-m", commit_msg], cwd=repo_dir)
        log.info("git commit complete", message=commit_msg)
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr.strip()
        # "nothing to commit" is not a real failure
        if "nothing to commit" in stderr or "nothing added to commit" in stderr:
            log.warning("Nothing new to commit — files may already be up to date")
            return pushed, failed
        log.error("git commit failed", stderr=stderr)
        return 0, failed + pushed

    # 7. Push — inject token into remote URL at runtime only
    try:
        _git(["push", _authenticated_remote(), "HEAD:main"], cwd=repo_dir)
        log.info("git push complete", pushed=pushed, weeks=weeks_str)
    except subprocess.CalledProcessError as exc:
        log.error("git push failed", stderr=exc.stderr.strip())
        return 0, failed + pushed

    return pushed, failed
