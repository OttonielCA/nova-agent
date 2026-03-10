"""
config.py — Nova environment loader and path resolver.
Run directly to verify all env vars and paths are configured correctly.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root (same directory as this file)
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

# --- Required env vars ---
_REQUIRED = [
    "OPENROUTER_API_KEY_NOVA",
    "GITHUB_TOKEN",
    "DISCORD_BOT_TOKEN",
    "DISCORD_CHANNEL_ID",
    "NOVA_REPO_URL",
]

_missing = [var for var in _REQUIRED if not os.environ.get(var)]
if _missing:
    raise EnvironmentError(
        f"Missing required environment variables: {', '.join(_missing)}\n"
        f"Copy .env.example to .env and fill in the values."
    )

# --- Exposed env vars ---
OPENROUTER_API_KEY_NOVA = os.environ["OPENROUTER_API_KEY_NOVA"]
GITHUB_TOKEN = os.environ["GITHUB_TOKEN"]
DISCORD_BOT_TOKEN = os.environ["DISCORD_BOT_TOKEN"]
DISCORD_CHANNEL_ID = os.environ["DISCORD_CHANNEL_ID"]
NOVA_REPO_URL = os.environ["NOVA_REPO_URL"]

# --- Workspace paths ---
WORKSPACE_DIR = ROOT_DIR / "workspace"
NOVA_QUEUE_REPO_DIR = WORKSPACE_DIR / "git-agents-sync-repo"
INGESTED_BRIEFS = WORKSPACE_DIR / "ingested_briefs.json"
ANALYZED_BRIEFS = WORKSPACE_DIR / "analyzed_briefs.json"
GENERATED_SCRIPTS = WORKSPACE_DIR / "generated_scripts.json"
PACKAGED_SCRIPTS = WORKSPACE_DIR / "packaged_scripts.json"
RUN_LOG = WORKSPACE_DIR / "run_log.json"
OUTPUT_QUEUE_DIR = WORKSPACE_DIR / "output-queue"

if __name__ == "__main__":
    print("=== Nova Config ===\n")
    print("Environment variables:")
    for var in _REQUIRED:
        val = os.environ[var]
        # Mask secrets — show first 6 chars only
        masked = val[:6] + "..." if len(val) > 6 else "***"
        print(f"  {var} = {masked}")

    print("\nResolved paths:")
    paths = {
        "ROOT_DIR": ROOT_DIR,
        "WORKSPACE_DIR": WORKSPACE_DIR,
        "NOVA_QUEUE_REPO_DIR": NOVA_QUEUE_REPO_DIR,
        "INGESTED_BRIEFS": INGESTED_BRIEFS,
        "ANALYZED_BRIEFS": ANALYZED_BRIEFS,
        "GENERATED_SCRIPTS": GENERATED_SCRIPTS,
        "PACKAGED_SCRIPTS": PACKAGED_SCRIPTS,
        "RUN_LOG": RUN_LOG,
        "OUTPUT_QUEUE_DIR": OUTPUT_QUEUE_DIR,
    }
    for name, path in paths.items():
        print(f"  {name} = {path}")

    print("\n✓ All environment variables loaded successfully.")
