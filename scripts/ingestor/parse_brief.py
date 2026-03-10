"""
scripts/ingestor/parse_brief.py — Parse a single nova-brief .md file into a dict.

Brief format:
  - YAML frontmatter between --- delimiters
  - Markdown body with: # Title, ## Hook, ## Summary, ## Key Points, ## Script Angle, ## Source Text
"""

from pathlib import Path

import yaml

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import lib.logger as log


def parse_brief(filepath: Path, week_folder: str) -> dict:
    """Parse a brief .md file into the ingested_briefs schema dict.

    Returns a dict on success. Raises ValueError on parse failure.
    """
    raw = filepath.read_text(encoding="utf-8")

    # --- Split frontmatter ---
    parts = raw.split("---")
    if len(parts) < 3:
        raise ValueError(f"Missing YAML frontmatter delimiters in {filepath.name}")

    frontmatter_raw = parts[1].strip()
    body_raw = "---".join(parts[2:]).strip()

    # --- Parse YAML ---
    try:
        fm = yaml.safe_load(frontmatter_raw)
    except yaml.YAMLError as exc:
        raise ValueError(f"YAML parse error in {filepath.name}: {exc}") from exc

    if not isinstance(fm, dict):
        raise ValueError(f"Frontmatter did not parse to a dict in {filepath.name}")

    # --- Extract H1 title ---
    title = ""
    for line in body_raw.splitlines():
        stripped = line.strip()
        if stripped.startswith("# ") and not stripped.startswith("## "):
            title = stripped[2:].strip()
            break

    # --- Split body into sections by ## headers ---
    sections: dict[str, str] = {}
    current_header = None
    current_lines: list[str] = []

    for line in body_raw.splitlines():
        if line.strip().startswith("## "):
            if current_header is not None:
                sections[current_header] = "\n".join(current_lines).strip()
            current_header = line.strip()[3:].strip().lower().replace(" ", "_")
            current_lines = []
        else:
            if current_header is not None:
                current_lines.append(line)

    if current_header is not None:
        sections[current_header] = "\n".join(current_lines).strip()

    # --- Parse key_points as list ---
    key_points: list[str] = []
    raw_kp = sections.get("key_points", "")
    for line in raw_kp.splitlines():
        stripped = line.strip()
        if stripped.startswith("- "):
            key_points.append(stripped[2:].strip())

    # --- Normalize engagement ---
    engagement = fm.get("engagement", {})
    if not isinstance(engagement, dict):
        engagement = {}

    # --- Build output dict ---
    brief = {
        "brief_filename": filepath.name,
        "week_folder": week_folder,
        "score": fm.get("score"),
        "source_url": fm.get("source_url", ""),
        "author": fm.get("author", ""),
        "date_found": str(fm.get("date_found", "")),
        "niche": fm.get("niche", ""),
        "content_style": fm.get("content_style", ""),
        "trend_terms": fm.get("trend_terms") or [],
        "engagement": engagement,
        "title": title,
        "hook": sections.get("hook", ""),
        "summary": sections.get("summary", ""),
        "key_points": key_points,
        "script_angle": sections.get("script_angle", ""),
        "source_text": sections.get("source_text", ""),
    }

    log.debug("Parsed brief", filename=filepath.name, title=title)
    return brief
