"""
scripts/writer/cta_builder.py — Generate a single universal platform-agnostic CTA.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import lib.logger as log
from lib.llm_client import call as llm_call

_MODEL = "anthropic/claude-sonnet-4-6"

_SYSTEM = (
    "You are a viral short-form video scriptwriter. "
    "You write punchy, platform-agnostic calls-to-action for short-form videos. "
    "Return ONLY a plain text string — no JSON, no markdown, no explanation."
)


def build_cta(brief: dict) -> str:
    """
    Generate a single universal CTA for the end of the video.

    Args:
        brief: Analyzed brief dict.

    Returns:
        str — the CTA text (plain spoken text, 10-15 words).

    Raises:
        RuntimeError: If LLM call fails after retries.
    """
    dominant_emotion = brief.get("dominant_emotion", "curiosity")
    content_archetype = brief.get("content_archetype", "")

    prompt = f"""Write a single CTA for the end of this short-form video. 10-15 words maximum.

Brief:
Title: {brief.get("title", "")}
Niche: {brief.get("niche", "")}
Dominant Emotion: {dominant_emotion}
Content Archetype: {content_archetype}

The CTA must:
- Work when spoken aloud (this is a video, not a caption)
- Drive the viewer to follow/subscribe and engage (comment, like, save)
- Feel natural, not salesy
- Match the energy of a {dominant_emotion} video
- Fit the content type: for step-by-step-guide use "Follow for more frameworks like this"; for breaking-news use "Follow so you never miss stories like this"; for educational-explainer use "Save this — you'll need it"; for listicle invite them to comment their pick; adapt naturally for any other archetype

Return ONLY the CTA text — no quotes, no labels, no explanation."""

    log.debug("Building CTA", filename=brief.get("brief_filename", "unknown"))
    raw = llm_call(prompt=prompt, system=_SYSTEM, max_tokens=200, model=_MODEL)

    cta = raw.strip()
    word_count = len(cta.split())

    if not (5 <= word_count <= 20):
        log.warning(
            "CTA word count outside expected range",
            filename=brief.get("brief_filename", "unknown"),
            word_count=word_count,
            cta=cta,
        )

    return cta
