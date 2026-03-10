"""
scripts/writer/arc_builder.py — Build the 3-beat story arc (tension, body, peak).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import lib.logger as log
from lib.llm_client import call as llm_call

_MODEL = "anthropic/claude-sonnet-4-6"

_SYSTEM = (
    "You are a viral short-form video scriptwriter specializing in 3-beat story arcs. "
    "You write for spoken delivery — natural, punchy, fast-paced. No jargon. No filler. "
    "Write at an 8th-grade reading level. Use everyday words. "
    "If a concept sounds technical, replace it with a comparison the average person already understands. "
    "Every sentence should feel like a small reveal that makes the next sentence unmissable. "
    "Return ONLY a JSON object — no explanation, no markdown, no code fences."
)

_EMOTION_PATTERNS = {
    "fomo":        "emphasize what others are already doing right now",
    "urgency":     "emphasize what others are already doing right now",
    "curiosity":   "withhold the key fact one more beat — make them need the answer",
    "shock":       "double down on the unexpectedness — make it feel impossible",
    "greed":       "hint at the financial or personal upside waiting for them",
    "excitement":  "hint at the financial or personal upside waiting for them",
    "inspiration": "amplify the possibility — make them feel like they could do this too",
    "awe":         "amplify the possibility — make them feel like they could do this too",
    "fear":        "surface the risk of doing nothing — what they stand to lose",
    "humor":       "lean into the absurdity — keep it light but pointed",
}
_EMOTION_FALLBACK = "build tension by raising a question the audience cannot ignore"

# Word budget constants
HOOK_EST    = 8
TENSION_EST = 25
PEAK_EST    = 25
CTA_EST     = 12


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


def build_arc(brief: dict, best_hook: str, target_word_count: int) -> dict:
    """
    Build the tension_builder, body, and peak_reveal sections of the script.

    Args:
        brief: Analyzed brief dict.
        best_hook: The selected hook text.
        target_word_count: Total target word count from Phase 2.

    Returns:
        dict with keys: tension_builder, body, peak_reveal

    Raises:
        ValueError: If LLM response cannot be parsed.
        RuntimeError: If LLM call fails after retries.
    """
    body_target = max(60, target_word_count - HOOK_EST - CTA_EST)  # tension + body + peak combined
    body_core_target = max(10, body_target - TENSION_EST - PEAK_EST)  # body section only

    key_points = brief.get("key_points", [])
    key_points_str = "; ".join(str(p) for p in key_points) if isinstance(key_points, list) else str(key_points)

    dominant_emotion = brief.get("dominant_emotion", "curiosity")
    emotion_instruction = _EMOTION_PATTERNS.get(dominant_emotion.lower(), _EMOTION_FALLBACK)
    content_archetype = brief.get("content_archetype", "")
    writer_directive = brief.get("writer_directive", "")

    archetype_structure = {
        "step-by-step-guide":     "tension_builder: deepen the promise that these steps will change something for them. body: walk through the actual steps from the brief with specifics — don't summarize, demonstrate each one. peak_reveal: the final step or the cumulative outcome the viewer can now achieve.",
        "breaking-news":          "tension_builder: establish what just happened and why it's unexpected. body: explain the full story — what occurred, what it means, who is affected. peak_reveal: the single most important implication or what the viewer should do next.",
        "educational-explainer":  "tension_builder: establish the misconception or gap in knowledge the viewer likely has. body: explain the truth clearly, step by step, using simple comparisons. peak_reveal: the practical takeaway — what the viewer now knows and can apply.",
        "listicle":               "tension_builder: tease that there are multiple things coming, ranked or ordered. body: deliver the list items with escalating reveals — build toward the best or most surprising. peak_reveal: the top item or the unexpected #1 that reframes everything.",
        "opinion-hot-take":       "tension_builder: state why this opinion is controversial and who it challenges. body: make the case — evidence, examples, and the counterargument the viewer is thinking. peak_reveal: the conclusion that forces the viewer to pick a side.",
        "case-study":             "tension_builder: introduce the subject and hint at the unexpected outcome. body: walk through what happened — setup, the turning point, the surprising result. peak_reveal: what the result proves and what the viewer can learn from it.",
        "story-driven":           "tension_builder: set the scene and introduce the central conflict or question. body: escalate the stakes — what went wrong, what was at risk, what had to change. peak_reveal: the resolution and the lesson it reveals.",
        "product-spotlight":      "tension_builder: surface the specific problem this solves that the viewer recognizes. body: show how it works with concrete examples or results — specifics, not vague claims. peak_reveal: the proof that it works and why the viewer should care now.",
    }
    archetype_instruction = archetype_structure.get(
        content_archetype.lower().strip(),
        "Follow the writer directive above to determine the structure of each section."
    )

    prompt = f"""Write the body of a short-form video script in three sections.

Brief:
Title: {brief.get("title", "")}
Niche: {brief.get("niche", "")}
Dominant Emotion: {dominant_emotion}
Content Archetype: {content_archetype}
Key Points: {key_points_str}
Script Angle: {brief.get("script_angle", "")}
Analyzer Notes: {brief.get("analyzer_notes", "")}
Hook (already written): {best_hook}

WRITER DIRECTIVE (follow this — it defines the script's purpose and structure):
{writer_directive}

Total target word count: {target_word_count} words
Body word budget (tension + body + peak combined): {body_target} words

Section rules:
- tension_builder (~25 words, 1-2 sentences): {emotion_instruction}. Archetype guidance: {archetype_instruction.split("tension_builder:")[1].split("body:")[0].strip() if "tension_builder:" in archetype_instruction else archetype_instruction}
- body (~{body_core_target} words): {archetype_instruction.split("body:")[1].split("peak_reveal:")[0].strip() if "body:" in archetype_instruction else f"3-beat arc — Setup (20%) | Conflict (50%) | Insight (30%). Cover these key points: {key_points_str}"}
  Writing rules for body:
  • Short sentences — aim for 10-15 words each. Never pack two ideas into one sentence.
  • Plain language — write as if explaining to a curious 16-year-old who knows nothing about this topic.
  • No technical terms — replace jargon, brand names, and acronyms with plain comparisons.
  • Dopamine loop — every sentence must either reveal something surprising OR set up why the next sentence matters.
  • CRITICAL: Use the actual content from the brief. Do not produce a generic summary — make the viewer feel they are learning or experiencing the real thing.
- peak_reveal (~25 words, 1-2 sentences): {archetype_instruction.split("peak_reveal:")[1].strip() if "peak_reveal:" in archetype_instruction else "The payoff moment — the most impactful reveal or insight."}

All three sections are plain spoken text — no labels, no markdown, no stage directions. Write for the ear.
Do NOT produce a generic engagement-optimized summary. Follow the writer directive.

Return ONLY this JSON:
{{
  "tension_builder": "...",
  "body": "...",
  "peak_reveal": "..."
}}"""

    log.debug("Building arc", filename=brief.get("brief_filename", "unknown"), body_target=body_target)
    raw = llm_call(prompt=prompt, system=_SYSTEM, max_tokens=1000, model=_MODEL)

    parsed = _parse_response(raw)

    return {
        "tension_builder": str(parsed["tension_builder"]),
        "body": str(parsed["body"]),
        "peak_reveal": str(parsed["peak_reveal"]),
    }
