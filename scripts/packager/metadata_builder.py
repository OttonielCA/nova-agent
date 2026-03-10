"""
scripts/packager/metadata_builder.py — Phase 4 LLM metadata generation.

One LLM call produces platform-specific posting metadata for TikTok,
Instagram Reels, and YouTube Shorts.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import lib.logger as log
from lib.llm_client import call as llm_call

_MODEL = "anthropic/claude-sonnet-4-6"
_MAX_TOKENS = 1000

_SYSTEM = (
    "You are a social media content strategist specializing in short-form video distribution. "
    "You write platform-optimized metadata for TikTok, Instagram Reels, and YouTube Shorts. "
    "Return ONLY a JSON object — no explanation, no markdown, no code fences."
)

_PROMPT_TEMPLATE = """\
Write platform-specific posting metadata for this short-form video. One script, three platforms.

Video brief:
Title: {title}
Niche: {niche}
Dominant Emotion: {dominant_emotion}
Virality Score: {virality_score}
Trend Terms: {trend_terms_str}
Duration: {duration_sec}s

Script:
{labeled_script}

Platform constraints and rules:

TIKTOK:
- title: max 100 chars, punchy, front-load the hook — shown in FYP feed
- caption: 80-150 words, conversational, extend the story or add context, end with a question to drive comments
- hashtags: exactly 5 hashtags — mix of niche-specific and broad trending tags (no # symbol, just the words)

INSTAGRAM REELS:
- caption: 60-120 words, more polished than TikTok, include a strong opening line (first 125 chars visible before "more"), end with a question
- hashtags: exactly 8 hashtags — mix of niche, topic, and broad (no # symbol)

YOUTUBE SHORTS:
- title: max 70 chars, SEO-optimized, include a primary keyword naturally
- description: 80-150 words, include keywords naturally, mention to like/subscribe/comment, end with a question
- tags: exactly 10 tags as a list of strings — mix of short keywords and longer phrases

Match the energy and emotion of a {dominant_emotion} video throughout. Keep all copy punchy — written for scroll-stopping, not for essays.

Return ONLY this JSON:
{{
  "tiktok": {{
    "title": "...",
    "caption": "...",
    "hashtags": ["word1", "word2", "word3", "word4", "word5"]
  }},
  "instagram": {{
    "caption": "...",
    "hashtags": ["word1", "word2", "word3", "word4", "word5", "word6", "word7", "word8"]
  }},
  "youtube": {{
    "title": "...",
    "description": "...",
    "tags": ["tag1", "tag2", "tag3", "tag4", "tag5", "tag6", "tag7", "tag8", "tag9", "tag10"]
  }}
}}\
"""


def _build_prompt(brief: dict) -> str:
    trend_terms_str = ", ".join(brief.get("trend_terms", []))
    script = brief.get("script", {})
    labeled_script = script.get("labeled", "")
    duration_sec = script.get("duration_sec", brief.get("target_duration_sec", ""))

    return _PROMPT_TEMPLATE.format(
        title=brief.get("title", ""),
        niche=brief.get("niche", ""),
        dominant_emotion=brief.get("dominant_emotion", ""),
        virality_score=brief.get("virality_score", ""),
        trend_terms_str=trend_terms_str,
        duration_sec=duration_sec,
        labeled_script=labeled_script,
    )


def _parse_response(raw: str) -> dict:
    """Parse JSON from LLM response, stripping markdown fences if needed."""
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        lines = [l for l in lines if not l.strip().startswith("```")]
        cleaned = "\n".join(lines).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Could not parse LLM JSON response: {raw[:200]}") from exc


def _validate(metadata: dict, filename: str) -> None:
    """Log warnings for constraint violations — never raise."""
    tk = metadata.get("tiktok", {})
    ig = metadata.get("instagram", {})
    yt = metadata.get("youtube", {})

    if len(tk.get("title", "")) > 100:
        log.warning("TikTok title exceeds 100 chars", filename=filename, length=len(tk["title"]))
    if len(tk.get("hashtags", [])) != 5:
        log.warning("TikTok hashtag count != 5", filename=filename, count=len(tk.get("hashtags", [])))

    if len(ig.get("hashtags", [])) != 8:
        log.warning("Instagram hashtag count != 8", filename=filename, count=len(ig.get("hashtags", [])))

    if len(yt.get("title", "")) > 70:
        log.warning("YouTube title exceeds 70 chars", filename=filename, length=len(yt["title"]))
    if len(yt.get("tags", [])) != 10:
        log.warning("YouTube tag count != 10", filename=filename, count=len(yt.get("tags", [])))


def generate_metadata(brief: dict) -> dict:
    """
    Generate platform-specific posting metadata for a single brief.

    Args:
        brief: Brief dict from Phase 3 (generated_scripts.json).

    Returns:
        Original brief merged with a ``platforms`` key containing
        ``tiktok``, ``instagram``, and ``youtube`` metadata dicts.

    Raises:
        ValueError: If LLM response cannot be parsed.
        RuntimeError: If LLM call fails after retries.
    """
    filename = brief.get("brief_filename", "unknown")
    prompt = _build_prompt(brief)

    log.debug("Calling LLM for metadata", filename=filename)
    raw_response = llm_call(prompt=prompt, system=_SYSTEM, max_tokens=_MAX_TOKENS, model=_MODEL)

    metadata = _parse_response(raw_response)
    _validate(metadata, filename)

    return {**brief, "platforms": metadata}
