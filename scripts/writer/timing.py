"""
scripts/writer/timing.py — Word-rate timing calculator for script sections.
"""

import re

SPEAKING_RATE = 2.3   # words per second (measured, reverent pace)
MIN_DURATION  = 2.5   # seconds minimum per section

VISUAL_MIN = 3.0   # minimum seconds per visual scene
VISUAL_MAX = 10.0  # maximum seconds per visual scene

_ORDER = ["HOOK", "TENSION", "BODY", "PEAK", "CTA"]


def calculate_timing(sections: dict, max_duration_sec: float) -> list:
    """
    Calculate start/end timestamps for each script section.

    Args:
        sections: dict mapping section name → text (HOOK, TENSION, BODY, PEAK, CTA)
        max_duration_sec: total duration cap from brief frontmatter

    Returns:
        List of dicts: {section, text, start_sec, end_sec, duration_sec}
    """
    raw: dict[str, float] = {}
    for label in _ORDER:
        text = sections.get(label, "")
        if not text:
            continue
        wc = len(text.split())
        raw[label] = max(wc / SPEAKING_RATE, MIN_DURATION)

    total = sum(raw.values())
    if total > max_duration_sec and total > 0:
        scale = max_duration_sec / total
        raw = {k: v * scale for k, v in raw.items()}

    result = []
    cursor = 0.0
    for label in _ORDER:
        if label not in raw:
            continue
        dur = raw[label]
        result.append({
            "section":      label,
            "text":         sections.get(label, ""),
            "start_sec":    round(cursor, 1),
            "end_sec":      round(cursor + dur, 1),
            "duration_sec": round(dur, 1),
        })
        cursor += dur

    return result


def _split_sentences(text: str) -> list[str]:
    """Split text into individual sentences."""
    parts = re.split(r'(?<=[.!?])\s+', text.strip())
    return [p.strip() for p in parts if p.strip()]


def subdivide_section(section: str, text: str, start_sec: float, duration_sec: float) -> list[dict]:
    """
    Break one section into 3–10 second visual beats by grouping sentences.

    If the section already fits in one beat (≤ VISUAL_MAX), returns a single scene.
    If a single sentence exceeds VISUAL_MAX on its own, it becomes its own scene.
    """
    sentences = _split_sentences(text)
    if not sentences:
        return []

    total_words = max(len(text.split()), 1)
    secs_per_word = duration_sec / total_words

    groups: list[list[str]] = []
    current: list[str] = []
    current_words = 0

    for sentence in sentences:
        sw = len(sentence.split())
        projected_dur = (current_words + sw) * secs_per_word

        # Flush current group if adding this sentence would exceed VISUAL_MAX
        # and current group already meets VISUAL_MIN
        if current and projected_dur > VISUAL_MAX and current_words * secs_per_word >= VISUAL_MIN:
            groups.append(current)
            current = [sentence]
            current_words = sw
        else:
            current.append(sentence)
            current_words += sw

    if current:
        groups.append(current)

    # Build scene dicts with accurate timestamps
    scenes = []
    cursor = start_sec
    for idx, group in enumerate(groups):
        group_text = " ".join(group)
        group_words = len(group_text.split())
        group_dur = round(group_words * secs_per_word, 1)
        scenes.append({
            "section":      section,
            "scene_index":  idx,
            "text":         group_text,
            "start_sec":    round(cursor, 1),
            "end_sec":      round(cursor + group_dur, 1),
            "duration_sec": group_dur,
        })
        cursor += group_dur

    # Fix rounding drift: snap last scene to exact section end
    if scenes:
        exact_end = round(start_sec + duration_sec, 1)
        scenes[-1]["end_sec"] = exact_end
        scenes[-1]["duration_sec"] = round(exact_end - scenes[-1]["start_sec"], 1)

    return scenes


def calculate_visual_scenes(timed_scenes: list) -> list:
    """
    Subdivide all timed_scenes into 3–10 second visual beats.

    Args:
        timed_scenes: output of calculate_timing()

    Returns:
        Flat list of visual scene dicts across all sections.
    """
    visual_scenes = []
    for scene in timed_scenes:
        sub = subdivide_section(
            scene["section"],
            scene["text"],
            scene["start_sec"],
            scene["duration_sec"],
        )
        visual_scenes.extend(sub)
    return visual_scenes
