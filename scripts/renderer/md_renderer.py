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
    "BODY":    '<break time="0.8s"/>',
    "PEAK":    '<break time="0.6s"/>',
}

_VISUAL_BEAT_BREAK = '<break time="0.2s"/>'


def _fmt_time(secs: float) -> str:
    total = round(secs)
    m, s = divmod(total, 60)
    return f"{m}:{s:02d}"


def render(brief: dict, skip_timing: bool = False) -> str:
    """Render a packaged brief dict into a markdown string."""
    sections = [
        _frontmatter(brief, skip_timing=skip_timing),
        f"# {brief.get('title', '')}",
        _script_section(brief, skip_timing=skip_timing),
        _tiktok_section(brief.get("platforms", {})),
        _instagram_section(brief.get("platforms", {})),
        _youtube_section(brief.get("platforms", {})),
        _analytics_section(brief),
        _raw_script_section(brief),
        _elevenlabs_section(brief),
    ]
    return "\n\n".join(sections) + "\n"


def _frontmatter(brief: dict, skip_timing: bool = False) -> str:
    script = brief.get("script", {})
    timed_scenes = script.get("timed_scenes", [])
    lines = [
        "---",
        f"brief: {brief.get('brief_filename', '')}",
        f"week: {brief.get('week_folder', '')}",
        f"niche: {brief.get('niche', '')}",
        f"virality_score: {brief.get('virality_score', '')}",
        f"dominant_emotion: {brief.get('dominant_emotion', '')}",
        f"duration_sec: {script.get('duration_sec', brief.get('target_duration_sec', ''))}",
        f"word_count: {script.get('actual_word_count', brief.get('target_word_count', ''))}",
    ]
    if not skip_timing and timed_scenes:
        lines.append("timed_scenes:")
        for scene in timed_scenes:
            lines.append(f"  - section: {scene['section']}")
            lines.append(f"    start_sec: {scene['start_sec']}")
            lines.append(f"    end_sec: {scene['end_sec']}")
    visual_scenes = script.get("visual_scenes", [])
    if not skip_timing and visual_scenes:
        lines.append("visual_scenes:")
        for vs in visual_scenes:
            lines.append(f"  - section: {vs['section']}")
            lines.append(f"    scene_index: {vs['scene_index']}")
            lines.append(f"    start_sec: {vs['start_sec']}")
            lines.append(f"    end_sec: {vs['end_sec']}")
            lines.append(f"    text: \"{vs['text'].replace(chr(34), chr(39))}\"")
    lines.append("---")
    return "\n".join(lines)


def _script_section(brief: dict, skip_timing: bool = False) -> str:
    script = brief.get("script", {})
    best_hook = brief.get("best_hook", "")
    hook_variants = brief.get("hook_variants", [])
    labeled = script.get("labeled", "")
    timed_scenes = script.get("timed_scenes", [])

    # Build timecode lookup: section → "0:00–0:04"
    timecodes: dict[str, str] = {}
    if not skip_timing and timed_scenes:
        for scene in timed_scenes:
            timecodes[scene["section"]] = (
                f"{_fmt_time(scene['start_sec'])}–{_fmt_time(scene['end_sec'])}"
            )

    # Build per-section visual beat lines for inline display
    visual_scenes = script.get("visual_scenes", [])
    beats_by_section: dict[str, list[str]] = {}
    if not skip_timing and visual_scenes:
        for vs in visual_scenes:
            sec = vs["section"]
            if sec not in beats_by_section:
                beats_by_section[sec] = []
            beats_by_section[sec].append(
                f"  \u25b8 [{_fmt_time(vs['start_sec'])}\u2013{_fmt_time(vs['end_sec'])}] {vs['text']}"
            )

    # Rewrite labeled text with timecoded headers and visual beat markers
    if timecodes or beats_by_section:
        new_lines = []
        suppress_body = False
        for line in labeled.splitlines():
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                label = stripped[1:-1]
                has_beats = label in beats_by_section and len(beats_by_section[label]) > 1
                suppress_body = has_beats
                if label in timecodes:
                    new_lines.append(f"[{label} | {timecodes[label]}]")
                else:
                    new_lines.append(line)
                # Inject visual beat markers for sections that have >1 beat
                if has_beats:
                    new_lines.extend(beats_by_section[label])
            else:
                if not suppress_body:
                    new_lines.append(line)
        labeled = "\n".join(new_lines)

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
    script = brief.get("script", {})
    labeled = script.get("labeled", "")
    visual_scenes = script.get("visual_scenes", [])
    dominant_emotion = brief.get("dominant_emotion", "curiosity").lower()

    # Group visual_scenes text by section
    vs_by_section: dict[str, list[str]] = {}
    for vs in visual_scenes:
        sec = vs["section"]
        if sec not in vs_by_section:
            vs_by_section[sec] = []
        vs_by_section[sec].append(vs["text"])

    # Parse labeled sections into a dict (fallback for single-beat or skip_timing)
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

    # Rebuild script with section breaks and visual beat breaks
    order = ["HOOK", "TENSION", "BODY", "PEAK", "CTA"]
    ssml_parts: list[str] = []
    for i, label in enumerate(order):
        beats = vs_by_section.get(label, [])
        if len(beats) > 1:
            section_text = f" {_VISUAL_BEAT_BREAK} ".join(beats)
        elif len(beats) == 1:
            section_text = beats[0]
        else:
            section_text = sections.get(label, "")
        if not section_text:
            continue
        ssml_parts.append(section_text)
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
