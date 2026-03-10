"""
scripts/analyzer/score_brief.py — LLM virality analysis for a single brief.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import lib.logger as log
from lib.llm_client import call as llm_call

_SYSTEM = (
    "You are a viral content analyst. Analyze content briefs and return ONLY a JSON object "
    "— no explanation, no markdown, no code fences."
)


def _build_prompt(brief: dict) -> str:
    engagement = brief.get("engagement", {})
    views = engagement.get("views", "N/A")
    viral_ratio = engagement.get("viral_ratio", "N/A")
    bookmarks = engagement.get("bookmarks", "N/A")

    key_points = brief.get("key_points", [])
    if isinstance(key_points, list):
        key_points_str = "; ".join(str(p) for p in key_points)
    else:
        key_points_str = str(key_points)

    return f"""Analyze this content brief and return a JSON object with exactly these fields:
- virality_score (int 1-100): How likely this content goes viral based on topic, engagement, hook strength, and trend relevance
- dominant_emotion (str): The single strongest emotion this content triggers (e.g. curiosity, urgency, excitement, fear, awe, humor)
- primary_hook_type (str): The hook archetype (e.g. shock-stat, bold-claim, question, contradiction, secret-reveal, before-after)
- analyzer_notes (str): 1-2 sentences on why this scored as it did
- content_depth_score (int 1-100): Does this brief contain enough real, actionable information to write a complete and valuable video script? Score LOW (1-49) if: the source is just a teaser or thread opener promising content that isn't included, the key points are meta-statements ("save this", "here are X things") without revealing what those things actually are, or the brief depends on an external link/thread for the actual value. Score HIGH (50-100) if: the brief contains concrete facts, steps, examples, data, or insights that can be explained directly in a script.
- viability_notes (str): 1-2 sentences explaining the content_depth_score — what specific information is present or missing that drove the score.
- content_archetype (str): The content type that best describes this brief. Choose from these examples — step-by-step-guide, breaking-news, educational-explainer, listicle, opinion-hot-take, case-study, story-driven, product-spotlight — or invent a more accurate label if none of these fit (e.g. interview-transcript, data-report, trend-analysis).
- writer_directive (str): 2-3 sentences of concrete structural instructions for the script writer on how to shape the video given this archetype and content. Be specific to the content — not generic engagement advice. Tell the writer what narrative structure to follow and what the viewer should walk away knowing or being able to do.

Brief:
Title: {brief.get("title", "")}
Niche: {brief.get("niche", "")}
Content Style: {brief.get("content_style", "")}
Hook: {brief.get("hook", "")}
Summary: {brief.get("summary", "")}
Key Points: {key_points_str}
Script Angle: {brief.get("script_angle", "")}
Source Text: {brief.get("source_text", "")}
Engagement: views={views}, viral_ratio={viral_ratio}, bookmarks={bookmarks}
Pulse Score: {brief.get("score", "")}

Return ONLY the JSON object."""


def _parse_response(raw: str) -> dict:
    """Parse JSON from LLM response, stripping markdown fences if needed."""
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # Strip markdown code fences and retry
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        # Remove first and last fence lines
        lines = [l for l in lines if not l.strip().startswith("```")]
        cleaned = "\n".join(lines).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Could not parse LLM JSON response: {raw[:200]}") from exc


def _compute_duration(virality_score: int) -> tuple[int, int]:
    """Deterministically compute target duration and word count from virality score."""
    if virality_score < 60:
        duration_sec = 40
    elif virality_score < 80:
        duration_sec = 50
    else:
        duration_sec = 55
    word_count = round((duration_sec / 60) * 140)
    return duration_sec, word_count


def analyze_brief(brief: dict) -> dict:
    """
    Run LLM virality analysis on a single brief and return enriched dict.

    Args:
        brief: Parsed brief dict from Phase 1.

    Returns:
        Original brief merged with: virality_score, dominant_emotion,
        primary_hook_type, analyzer_notes, content_depth_score, viability_notes,
        content_archetype, writer_directive, target_duration_sec, target_word_count.

    Raises:
        ValueError: If LLM response cannot be parsed.
        RuntimeError: If LLM call fails after retries.
    """
    prompt = _build_prompt(brief)

    log.debug("Calling LLM for brief", filename=brief.get("brief_filename", "unknown"))
    raw_response = llm_call(prompt=prompt, system=_SYSTEM, max_tokens=700)

    parsed = _parse_response(raw_response)

    virality_score = int(parsed["virality_score"])
    duration_sec, word_count = _compute_duration(virality_score)

    return {
        **brief,
        "virality_score": virality_score,
        "dominant_emotion": str(parsed["dominant_emotion"]),
        "primary_hook_type": str(parsed["primary_hook_type"]),
        "analyzer_notes": str(parsed["analyzer_notes"]),
        "content_depth_score": int(parsed["content_depth_score"]),
        "viability_notes": str(parsed["viability_notes"]),
        "content_archetype": str(parsed["content_archetype"]),
        "writer_directive": str(parsed["writer_directive"]),
        "target_duration_sec": duration_sec,
        "target_word_count": word_count,
    }
