"""
scripts/writer/hooks.py — Generate 3 hook variants and select the best.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import lib.logger as log
from lib.llm_client import call as llm_call

_MODEL = "anthropic/claude-sonnet-4-6"

_SYSTEM = (
    "You are a viral short-form video hook writer. "
    "Your job is to write scroll-stopping opening lines for TikTok, Instagram Reels, and YouTube Shorts. "
    "Return ONLY a JSON object — no explanation, no markdown, no code fences."
)


def _trim_hook(text: str) -> str:
    return " ".join(text.split()[:12])


def _parse_response(raw: str) -> dict:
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


def generate_hooks(brief: dict) -> dict:
    """
    Generate 3 hook variants for a brief and return the best one.

    Returns:
        dict with keys: best_hook (str), hook_variants (list of dicts with text + score)

    Raises:
        ValueError: If LLM response cannot be parsed or does not contain exactly 3 variants.
        RuntimeError: If LLM call fails after retries.
    """
    key_points = brief.get("key_points", [])
    key_points_str = "; ".join(str(p) for p in key_points) if isinstance(key_points, list) else str(key_points)

    primary_hook_type = brief.get("primary_hook_type", "question")
    dominant_emotion = brief.get("dominant_emotion", "curiosity")
    content_archetype = brief.get("content_archetype", "")
    writer_directive = brief.get("writer_directive", "")

    prompt = f"""Write 3 hook variants for this content brief. Each hook must be ≤12 words and stop the scroll instantly.

Brief:
Title: {brief.get("title", "")}
Niche: {brief.get("niche", "")}
Content Style: {brief.get("content_style", "")}
Dominant Emotion: {dominant_emotion}
Primary Hook Type: {primary_hook_type}
Content Archetype: {content_archetype}
Writer Directive: {writer_directive}
Key Points: {key_points_str}
Script Angle: {brief.get("script_angle", "")}
Virality Score: {brief.get("virality_score", "")}

Hook type formulas:
- question: "Why did [X] just [unexpected action]?"
- shock-stat: "[Shocking number] [context in 5 words]"
- secret-reveal: "Nobody is telling you about [X]"
- challenge/contradiction: "You're doing [X] wrong — here's why"
- bold-claim: "[Bold declarative claim]"

Use hook type "{primary_hook_type}" and lean into the emotion "{dominant_emotion}".
The hook must tease the specific type of content described by the archetype — not just generic engagement.
For example: a step-by-step-guide hook teases the number of steps or the outcome; a listicle hook promises a ranked reveal; a breaking-news hook leads with urgency and recency.
Score each hook 1-100 on scroll-stopping power.

Return ONLY this JSON:
{{
  "hook_variants": [
    {{"text": "...", "score": 85}},
    {{"text": "...", "score": 78}},
    {{"text": "...", "score": 73}}
  ]
}}"""

    log.debug("Generating hooks", filename=brief.get("brief_filename", "unknown"))
    raw = llm_call(prompt=prompt, system=_SYSTEM, max_tokens=500, model=_MODEL)

    parsed = _parse_response(raw)
    variants = parsed.get("hook_variants", [])

    if len(variants) != 3:
        raise ValueError(f"Expected exactly 3 hook variants, got {len(variants)}")

    # Trim each hook to 12 words
    for v in variants:
        v["text"] = _trim_hook(v["text"])

    # Sort descending by score
    variants.sort(key=lambda v: v.get("score", 0), reverse=True)

    best_hook = variants[0]["text"]

    return {
        "best_hook": best_hook,
        "hook_variants": variants,
    }
