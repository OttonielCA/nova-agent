"""
scripts/writer/script_engine.py — Orchestrates 1 brief → 1 complete script.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import lib.logger as log
from scripts.writer.hooks import generate_hooks
from scripts.writer.arc_builder import build_arc
from scripts.writer.cta_builder import build_cta
from scripts.writer.timing import calculate_timing, calculate_visual_scenes


def generate_script(brief: dict, skip_timing: bool = False) -> dict:
    """
    Run all 3 LLM calls for a single brief and return the enriched script dict.

    Args:
        brief: Analyzed brief dict (from Phase 2).

    Returns:
        Original brief merged with hook_variants, best_hook, and script dict.

    Raises:
        ValueError: If any sub-module fails to parse LLM output.
        RuntimeError: If any LLM call fails after retries.
    """
    target_word_count = brief.get("target_word_count", 117)
    target_duration_sec = brief.get("target_duration_sec", 50)
    filename = brief.get("brief_filename", "unknown")

    # Call 1: hooks
    log.debug("Generating hooks", filename=filename)
    hooks_result = generate_hooks(brief)
    best_hook = hooks_result["best_hook"]

    # Call 2: arc
    log.debug("Building arc", filename=filename)
    arc = build_arc(brief, best_hook, target_word_count)

    # Call 3: CTA
    log.debug("Building CTA", filename=filename)
    cta_text = build_cta(brief)

    # Assemble labeled and raw scripts
    labeled = (
        f"[HOOK]\n{best_hook}\n\n"
        f"[TENSION]\n{arc['tension_builder']}\n\n"
        f"[BODY]\n{arc['body']}\n\n"
        f"[PEAK]\n{arc['peak_reveal']}\n\n"
        f"[CTA]\n{cta_text}"
    )

    raw = " ".join([
        best_hook,
        arc["tension_builder"],
        arc["body"],
        arc["peak_reveal"],
        cta_text,
    ]).strip()

    actual_word_count = len(raw.split())

    # Build timed scenes (unless skipped)
    timed_scenes = []
    if not skip_timing:
        section_texts = {
            "HOOK":    best_hook,
            "TENSION": arc["tension_builder"],
            "BODY":    arc["body"],
            "PEAK":    arc["peak_reveal"],
            "CTA":     cta_text,
        }
        timed_scenes = calculate_timing(section_texts, target_duration_sec)

    visual_scenes = []
    if not skip_timing:
        visual_scenes = calculate_visual_scenes(timed_scenes)

    if actual_word_count > target_word_count * 1.10:
        log.warning(
            "Script exceeds target word count by >10%",
            filename=filename,
            actual_word_count=actual_word_count,
            target_word_count=target_word_count,
        )

    return {
        **brief,
        "hook_variants": hooks_result["hook_variants"],
        "best_hook": best_hook,
        "script": {
            "duration_sec": target_duration_sec,
            "target_word_count": target_word_count,
            "actual_word_count": actual_word_count,
            "labeled": labeled,
            "raw": raw,
            "timed_scenes": timed_scenes,
            "visual_scenes": visual_scenes,
        },
    }
