"""
scripts/ingestor/fetch_briefs.py — Clone/pull git-agents-sync repo and discover brief files.
"""

from pathlib import Path
from urllib.parse import urlparse, urlunparse

import git

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import config
import lib.logger as log


def _build_auth_url() -> str:
    """Inject GITHUB_TOKEN into NOVA_REPO_URL for authenticated git access."""
    parsed = urlparse(config.NOVA_REPO_URL)
    authed = parsed._replace(netloc=f"{config.GITHUB_TOKEN}@{parsed.hostname}")
    return urlunparse(authed)


def sync_repo() -> Path:
    """Clone git-agents-sync repo if not present, otherwise pull latest.

    Returns the path to the local repo root.
    Raises on failure — caller should fail fast.
    """
    repo_dir = config.NOVA_QUEUE_REPO_DIR
    auth_url = _build_auth_url()

    if repo_dir.exists() and (repo_dir / ".git").exists():
        log.info("Pulling git-agents-sync repo", path=str(repo_dir))
        repo = git.Repo(repo_dir)
        repo.remotes.origin.pull()
        log.info("Pull complete")
    else:
        log.info("Cloning git-agents-sync repo", dest=str(repo_dir))
        repo_dir.parent.mkdir(parents=True, exist_ok=True)
        git.Repo.clone_from(auth_url, repo_dir)
        log.info("Clone complete")

    return repo_dir


def discover_week_folders() -> list[Path]:
    """Return all pulse-briefs/week-* folders, sorted lexicographically (chronological)."""
    briefs_root = config.NOVA_QUEUE_REPO_DIR / "pulse-briefs"
    if not briefs_root.exists():
        log.warning("pulse-briefs/ not found in repo", path=str(briefs_root))
        return []

    folders = sorted(briefs_root.glob("week-*"))
    log.debug("Discovered week folders", count=len(folders))
    return folders


def list_briefs(week_folder: Path) -> list[Path]:
    """Return all .md files in a week folder, sorted."""
    return sorted(week_folder.glob("*.md"))
