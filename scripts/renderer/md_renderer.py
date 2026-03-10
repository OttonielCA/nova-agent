"""
scripts/renderer/md_renderer.py — Phase 5 markdown renderer.

Pure function: takes a packaged brief dict, returns a markdown string.
No I/O, no LLM, no side effects.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

_VOICE_STYLE = {
    "fear":        "Controlled urgency and tension. Measured pace that builds. Hard pauses after key reveals. Voice stays low and serious throughout.",
    "shock":       "Start fast and punchy. Hit the shocking facts hard. Pause to let them land. Build intensity toward the peak.",
    "curiosity":   "Slightly conspiratorial tone. Draw out key words. Pause before the reveal. Conversational but intense.",
    "fomo":        "Energetic and direct. Fast pace. Slight urgency throughout. Emphasize the 'what you're missing' moments.",
    "urgency":     "Fast, punchy, and relentless. Short pauses only. Emphasize action words. Keep energy high from start to finish.",
    "greed":       "Confident and enticing. Pause after dollar amounts and key figures. Slightly lower and slower on big numbers.",
    "excitement":  "High energy throughout. Fast pace. Enthusiastic but not frantic. Build toward the peak reveal.",
    "inspiration": "Warm and empowering. Moderate pace. Let the inspiring moments breathe. Hopeful tone throughout.",
    "awe":         "Measured and reverent. Slow down on the most impressive facts. Let silence do the work after peak moments.",
    "humor":       "Light and playful. Quick tempo. Timing is everything — pause just before the punchline.",
}

_SECTION_BREAKS = {
    "HOOK":    '<break time="0.7s"/>',
    "TENSION": '<break time="0.5s"/>',
    "BODY":    '<break time="0.5s"/>',
    "PEAK":    '<break time="0.7s"/>',
}


def render(brief: dict) -> str:
    """Render a packaged brief dict into a markdown string."""
    sections = [
        _frontmatter(brief),
        f"# {brief.get('title', '')}",
        _script_section(brief),
        _tiktok_section(brief.get("platforms", {})),
        _instagram_section(brief.get("platforms", {})),
        _youtube_section(brief.get("platforms", {})),
        _analytics_section(brief),
        _raw_script_section(brief),
        _elevenlabs_section(brief),
    ]
    return "\n\n".join(sections) + "\n"


def _frontmatter(brief: dict) -> str:
    script = brief.get("script", {})
    lines = [
        "---",
        f"brief: {brief.get('brief_filename', '')}",
        f"week: {brief.get('week_folder', '')}",
        f"niche: {brief.get('niche', '')}",
        f"virality_score: {brief.get('virality_score', '')}",
        f"dominant_emotion: {brief.get('dominant_emotion', '')}",
        f"duration_sec: {script.get('duration_sec', brief.get('target_duration_sec', ''))}",
        f"word_count: {script.get('actual_word_count', brief.get('target_word_count', ''))}",
        "---",
    ]
    return "\n".join(lines)


def _script_section(brief: dict) -> str:
    script = brief.get("script", {})
    best_hook = brief.get("best_hook", "")
    hook_variants = brief.get("hook_variants", [])
    labeled = script.get("labeled", "")

    variants_lines = []
    for i, v in enumerate(hook_variants, 1):
        variants_lines.append(f"{i}. {v['text']} *(score: {v['score']})*")

    parts = [
        "## Script",
        f"**Best Hook:** {best_hook}",
        "### Hook Variants",
        "\n".join(variants_lines),
        "### Full Script",
        labeled,
    ]
    return "\n\n".join(parts)


def _tiktok_section(platforms: dict) -> str:
    tiktok = platforms.get("tiktok", {})
    title = tiktok.get("title", "")
    caption = tiktok.get("caption", "")
    hashtags = " ".join(f"#{tag}" for tag in tiktok.get("hashtags", []))

    parts = [
        "## TikTok",
        f"**Title:** {title}",
        f"**Caption:**\n{caption}",
        f"**Hashtags:** {hashtags}",
    ]
    return "\n\n".join(parts)


def _instagram_section(platforms: dict) -> str:
    instagram = platforms.get("instagram", {})
    caption = instagram.get("caption", "")
    hashtags = " ".join(f"#{tag}" for tag in instagram.get("hashtags", []))

    parts = [
        "## Instagram Reels",
        f"**Caption:**\n{caption}",
        f"**Hashtags:** {hashtags}",
    ]
    return "\n\n".join(parts)


def _youtube_section(platforms: dict) -> str:
    youtube = platforms.get("youtube", {})
    title = youtube.get("title", "")
    description = youtube.get("description", "")
    tags = ", ".join(youtube.get("tags", []))

    parts = [
        "## YouTube Shorts",
        f"**Title:** {title}",
        f"**Description:**\n{description}",
        f"**Tags:** {tags}",
    ]
    return "\n\n".join(parts)


def _raw_script_section(brief: dict) -> str:
    raw = brief.get("script", {}).get("raw", "")
    return f"## Copy-Paste Script\n\n{raw}"


def _elevenlabs_section(brief: dict) -> str:
    labeled = brief.get("script", {}).get("labeled", "")
    dominant_emotion = brief.get("dominant_emotion", "curiosity").lower()

    # Parse labeled sections into a dict
    sections: dict[str, str] = {}
    current_label: str | None = None
    current_lines: list[str] = []
    for line in labeled.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if current_label is not None:
                sections[current_label] = "\n".join(current_lines).strip()
            current_label = stripped[1:-1]
            current_lines = []
        else:
            current_lines.append(line)
    if current_label is not None:
        sections[current_label] = "\n".join(current_lines).strip()

    # Rebuild script with <break> tags between sections
    order = ["HOOK", "TENSION", "BODY", "PEAK", "CTA"]
    ssml_parts: list[str] = []
    for i, label in enumerate(order):
        text = sections.get(label, "")
        if not text:
            continue
        ssml_parts.append(text)
        if i < len(order) - 1 and label in _SECTION_BREAKS:
            ssml_parts.append(_SECTION_BREAKS[label])
    ssml_script = " ".join(ssml_parts)

    voice_style = _VOICE_STYLE.get(
        dominant_emotion,
        "Natural pace with clear delivery. Pause after key moments.",
    )

    parts = [
        "## ElevenLabs Ready",
        "### Voice Settings Prompt",
        f"_{voice_style}_",
        "### Script",
        ssml_script,
    ]
    return "\n\n".join(parts)


def _analytics_section(brief: dict) -> str:
    engagement = brief.get("engagement", {})
    author = brief.get("author", "")
    date_found = brief.get("date_found", "")
    views = engagement.get("views", 0)
    likes = engagement.get("likes", 0)
    bookmarks = engagement.get("bookmarks", 0)
    viral_ratio = engagement.get("viral_ratio", 0)
    score = brief.get("score", "")
    virality_score = brief.get("virality_score", "")
    content_depth_score = brief.get("content_depth_score", "")

    lines = [
        "## Analytics",
        f"- **Source:** {author} · {date_found}",
        f"- **Views:** {views:,} · **Likes:** {likes:,} · **Bookmarks:** {bookmarks:,} · **Viral Ratio:** {viral_ratio}",
        f"- **Pulse Score:** {score} · **Virality Score:** {virality_score} · **Content Depth:** {content_depth_score}",
    ]
    return "\n".join(lines)
