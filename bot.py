"""
bot.py — Nova Discord bot (Phase 9).
14 slash commands: pipeline control, status, script management, utilities.
"""

import asyncio
import io
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import discord
from discord import app_commands

sys.path.insert(0, str(Path(__file__).parent))
import config
import lib.logger as log

ROOT_DIR = Path(__file__).parent

# ---------------------------------------------------------------------------
# Bot setup
# ---------------------------------------------------------------------------

intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)

_executor = ThreadPoolExecutor(max_workers=2)

EMBED_PURPLE = 0x9B59B6
EMBED_GREEN = 0x2ECC71
EMBED_RED = 0xE74C3C
EMBED_YELLOW = 0xF39C12


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def _load_run_log() -> dict:
    """Read run_log.json safely, return {} on missing/corrupt."""
    try:
        return json.loads(config.RUN_LOG.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _discover_weeks() -> list[Path]:
    """Return sorted week folders from pulse-briefs/."""
    briefs_root = config.NOVA_QUEUE_REPO_DIR / "pulse-briefs"
    if not briefs_root.exists():
        return []
    return sorted(briefs_root.glob("week-*"))


def _count_scripted(week_name: str) -> tuple[int, int]:
    """Return (total_briefs, scripted_count) for a week."""
    briefs_dir = config.NOVA_QUEUE_REPO_DIR / "pulse-briefs" / week_name
    scripts_dir = config.NOVA_QUEUE_REPO_DIR / "nova-scripts" / week_name

    briefs = list(briefs_dir.glob("*.md")) if briefs_dir.exists() else []
    scripted_names = {p.name for p in scripts_dir.glob("*.md")} if scripts_dir.exists() else set()

    scripted_count = sum(1 for b in briefs if b.name in scripted_names)
    return len(briefs), scripted_count


def _find_brief(name: str, week: str | None = None) -> tuple[str, str] | None:
    """
    Partial match on brief filename across pulse-briefs/.
    Returns (week_folder_name, filename) or None.
    """
    briefs_root = config.NOVA_QUEUE_REPO_DIR / "pulse-briefs"
    if not briefs_root.exists():
        return None

    search_weeks: list[Path] = []
    if week:
        candidate = briefs_root / week
        if candidate.exists():
            search_weeks = [candidate]
    else:
        search_weeks = _discover_weeks()

    # Normalise: strip .md suffix for matching
    name_lower = name.lower().removesuffix(".md")

    matches: list[tuple[str, str]] = []
    for week_dir in search_weeks:
        for brief_file in week_dir.glob("*.md"):
            if name_lower in brief_file.stem.lower():
                matches.append((week_dir.name, brief_file.name))

    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        # Prefer exact stem match
        for week_name, fname in matches:
            if fname.lower().removesuffix(".md") == name_lower:
                return (week_name, fname)
        # Return first match
        return matches[0]
    return None


def _latest_week() -> str | None:
    """Return the name of the most recent week folder, or None."""
    weeks = _discover_weeks()
    return weeks[-1].name if weeks else None


def _read_brief_file(week_name: str, filename: str) -> str:
    """Read raw content of a brief .md file."""
    path = config.NOVA_QUEUE_REPO_DIR / "pulse-briefs" / week_name / filename
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


def _find_script_file(filename: str) -> Path | None:
    """Look for a script in nova-scripts/ (all weeks) then output-queue/."""
    scripts_root = config.NOVA_QUEUE_REPO_DIR / "nova-scripts"
    if scripts_root.exists():
        for week_dir in scripts_root.iterdir():
            candidate = week_dir / filename
            if candidate.exists():
                return candidate

    output_candidate = config.OUTPUT_QUEUE_DIR / filename
    if output_candidate.exists():
        return output_candidate

    return None


def _load_packaged_brief(filename: str) -> dict | None:
    """Load a brief dict from packaged_scripts.json by filename."""
    try:
        data = json.loads(config.PACKAGED_SCRIPTS.read_text(encoding="utf-8"))
        briefs = data if isinstance(data, list) else data.get("briefs", [])
        for b in briefs:
            if b.get("brief_filename") == filename:
                return b
    except Exception:
        pass
    return None


def _parse_brief_md(content: str, filename: str, week: str) -> dict:
    """
    Parse raw brief markdown into a minimal dict for generate_hooks().
    Extracts YAML-like metadata from the front matter.
    """
    import re

    brief: dict = {
        "brief_filename": filename,
        "week_folder": week,
        "title": "",
        "niche": "",
        "content_style": "",
        "dominant_emotion": "curiosity",
        "primary_hook_type": "question",
        "key_points": [],
        "script_angle": "",
        "virality_score": 0,
    }

    # Try to extract metadata from markdown
    title_match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
    if title_match:
        brief["title"] = title_match.group(1).strip()

    for field in ("niche", "content_style", "dominant_emotion", "primary_hook_type",
                  "script_angle", "virality_score"):
        pattern = rf"(?i){re.escape(field.replace('_', '[_ ]'))}[:\s]+(.+)"
        m = re.search(pattern, content)
        if m:
            val = m.group(1).strip().strip('"\'')
            if field == "virality_score":
                try:
                    brief[field] = int(val)
                except ValueError:
                    pass
            else:
                brief[field] = val

    # Key points: bullet lines
    bullets = re.findall(r"^[-*]\s+(.+)$", content, re.MULTILINE)
    if bullets:
        brief["key_points"] = bullets[:5]

    return brief


def _run_pipeline_sync(args: list[str]) -> tuple[int, str]:
    """Blocking: run nova.py with args, return (returncode, output)."""
    cmd = [sys.executable, str(ROOT_DIR / "nova.py")] + args
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    combined = (result.stdout + result.stderr).strip()
    return result.returncode, combined[-3000:] if len(combined) > 3000 else combined


async def _run_pipeline(args: list[str]) -> tuple[int, str]:
    """Run nova.py in thread pool. Returns (returncode, last 3000 chars of output)."""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(_executor, _run_pipeline_sync, args)


async def _auto_sync() -> None:
    """Pull git-agents-sync repo silently before any command. Logs errors but never raises."""
    loop = asyncio.get_event_loop()
    try:
        from scripts.ingestor.fetch_briefs import sync_repo
        await loop.run_in_executor(_executor, sync_repo)
        log.info("Auto-sync complete")
    except Exception as exc:
        log.error("Auto-sync failed", error=str(exc))


def _build_run_embed(returncode: int, args: list[str], output: str) -> discord.Embed:
    """Build result embed from pipeline run output."""
    if returncode == 0:
        embed = discord.Embed(
            title="Pipeline Complete",
            description="All phases ran successfully.",
            color=EMBED_GREEN,
        )
    else:
        embed = discord.Embed(
            title="Pipeline Failed",
            description=f"Exit code: `{returncode}`",
            color=EMBED_RED,
        )

    args_str = " ".join(args) or "(no args)"
    embed.add_field(name="Command", value=f"`nova.py {args_str}`", inline=False)

    if output:
        # Discord embed field limit is 1024 chars; code block markers add 8 chars overhead
        limit = 1016 if returncode != 0 else 500
        shown = output[-limit:] if len(output) > limit else output
        embed.add_field(name="Output", value=f"```\n{shown}\n```", inline=False)

    embed.set_footer(text="Nova · Phase 9")
    return embed


# ---------------------------------------------------------------------------
# Confirmation view
# ---------------------------------------------------------------------------

class _ConfirmView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
        self.confirmed: bool | None = None

    @discord.ui.button(label="Run", style=discord.ButtonStyle.green)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.confirmed = True
        await interaction.response.defer()
        self.stop()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.grey)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.confirmed = False
        await interaction.response.edit_message(content="Cancelled.", view=None, embed=None)
        self.stop()


async def _confirm_and_run(
    interaction: discord.Interaction,
    preview_embed: discord.Embed,
    pipeline_args: list[str],
) -> None:
    """Show confirmation, wait, then run pipeline and send result."""
    view = _ConfirmView()
    await interaction.followup.send(embed=preview_embed, view=view)
    await view.wait()

    if not view.confirmed:
        return

    msg = await interaction.followup.send("⏳ Pipeline running…")
    returncode, output = await _run_pipeline(pipeline_args)
    result_embed = _build_run_embed(returncode, pipeline_args, output)
    await msg.edit(content=None, embed=result_embed)


# ---------------------------------------------------------------------------
# Group A — Core Pipeline
# ---------------------------------------------------------------------------

@tree.command(name="nova-run-week", description="Run full pipeline for a specific week.")
@app_commands.describe(week="Week folder name, e.g. week-10_2026-03-07")
async def nova_run_week(interaction: discord.Interaction, week: str):
    await interaction.response.defer()
    await _auto_sync()

    total, scripted = _count_scripted(week)
    unscripted = total - scripted

    embed = discord.Embed(
        title="Confirm: Run Week",
        description=f"Run full pipeline for **{week}**?\n\n{unscripted} unscripted brief(s) of {total} total.",
        color=EMBED_YELLOW,
    )
    await _confirm_and_run(interaction, embed, ["--week", week])


@tree.command(name="nova-run-brief", description="Run pipeline for a single brief.")
@app_commands.describe(
    brief_name="Partial or full brief filename (without .md)",
    week="Week folder (optional — auto-detected if omitted)",
)
async def nova_run_brief(interaction: discord.Interaction, brief_name: str, week: str | None = None):
    await interaction.response.defer()
    await _auto_sync()

    found = _find_brief(brief_name, week)
    if not found:
        await interaction.followup.send(
            embed=discord.Embed(
                title="Brief Not Found",
                description=f"No brief matching `{brief_name}`.",
                color=EMBED_RED,
            )
        )
        return

    week_name, filename = found
    embed = discord.Embed(
        title="Confirm: Run Brief",
        description=f"Run pipeline for **{filename}**\nin week `{week_name}`?",
        color=EMBED_YELLOW,
    )
    await _confirm_and_run(interaction, embed, ["--week", week_name, "--brief", filename])


@tree.command(name="nova-run-latest", description="Run full pipeline for the most recent week.")
async def nova_run_latest(interaction: discord.Interaction):
    await interaction.response.defer()
    await _auto_sync()

    week_name = _latest_week()
    if not week_name:
        await interaction.followup.send(
            embed=discord.Embed(title="No Weeks Found", description="pulse-briefs/ is empty.", color=EMBED_RED)
        )
        return

    total, scripted = _count_scripted(week_name)
    unscripted = total - scripted

    embed = discord.Embed(
        title="Confirm: Run Latest Week",
        description=f"Run full pipeline for **{week_name}**?\n\n{unscripted} unscripted brief(s) of {total} total.",
        color=EMBED_YELLOW,
    )
    await _confirm_and_run(interaction, embed, ["--week", week_name])


@tree.command(name="nova-dry-run", description="Dry-run pipeline (no git push, no Discord notify).")
@app_commands.describe(week="Week folder name")
async def nova_dry_run(interaction: discord.Interaction, week: str):
    await interaction.response.defer()
    await _auto_sync()

    total, scripted = _count_scripted(week)

    embed = discord.Embed(
        title="Confirm: Dry Run",
        description=f"Dry-run (no git push, no Discord) for **{week}**?\n\n{total} brief(s) total.",
        color=EMBED_YELLOW,
    )
    await _confirm_and_run(interaction, embed, ["--week", week, "--dry-run"])


@tree.command(name="nova-regenerate", description="Delete existing script and regenerate from brief.")
@app_commands.describe(
    brief_name="Partial or full brief filename",
    week="Week folder (optional)",
)
async def nova_regenerate(interaction: discord.Interaction, brief_name: str, week: str | None = None):
    await interaction.response.defer()
    await _auto_sync()

    found = _find_brief(brief_name, week)
    if not found:
        await interaction.followup.send(
            embed=discord.Embed(
                title="Brief Not Found",
                description=f"No brief matching `{brief_name}`.",
                color=EMBED_RED,
            )
        )
        return

    week_name, filename = found
    embed = discord.Embed(
        title="Confirm: Regenerate Script",
        description=(
            f"Regenerate **{filename}** (overwrites existing script)?\n"
            f"Week: `{week_name}`"
        ),
        color=EMBED_YELLOW,
    )

    view = _ConfirmView()
    await interaction.followup.send(embed=embed, view=view)
    await view.wait()

    if not view.confirmed:
        return

    # Delete existing script before running
    script_repo_path = config.NOVA_QUEUE_REPO_DIR / "nova-scripts" / week_name / filename
    if script_repo_path.exists():
        script_repo_path.unlink()
        log.info("Deleted script for regeneration", path=str(script_repo_path))

    output_path = config.OUTPUT_QUEUE_DIR / filename
    if output_path.exists():
        output_path.unlink()
        log.info("Deleted output-queue script for regeneration", path=str(output_path))

    msg = await interaction.followup.send("⏳ Regenerating…")
    returncode, output = await _run_pipeline(["--week", week_name, "--brief", filename])
    result_embed = _build_run_embed(returncode, ["--week", week_name, "--brief", filename], output)
    await msg.edit(content=None, embed=result_embed)


# ---------------------------------------------------------------------------
# Group B — Status / Navigation
# ---------------------------------------------------------------------------

@tree.command(name="nova-status", description="Show last run stats and pending brief count.")
async def nova_status(interaction: discord.Interaction):
    await interaction.response.defer()
    await _auto_sync()

    run_log = _load_run_log()

    embed = discord.Embed(title="Nova Status", color=EMBED_PURPLE)

    if run_log:
        status = run_log.get("status", "unknown")
        status_icon = "✅" if status == "complete" else ("❌" if status == "failed" else "⏳")
        embed.add_field(
            name="Last Run",
            value=(
                f"{status_icon} **{status}**\n"
                f"Week: `{run_log.get('week', '—')}`\n"
                f"Brief: `{run_log.get('brief', 'all')}`\n"
                f"Dry run: {'Yes' if run_log.get('dry_run') else 'No'}\n"
                f"Started: `{run_log.get('start_time', '—')}`\n"
                f"Ended: `{run_log.get('end_time', '—')}`"
            ),
            inline=False,
        )

        phases = run_log.get("phases", {})
        if phases:
            phase_lines = []
            for name, info in phases.items():
                s = info.get("status", "?")
                icon = "✅" if s == "complete" else ("⏳" if s == "skipped" else "❌")
                dur = info.get("duration_sec", 0)
                phase_lines.append(f"{icon} `{name}` — {dur}s")
            embed.add_field(name="Phases", value="\n".join(phase_lines), inline=False)
    else:
        embed.description = "No run log found. Pipeline has not been run yet."

    # Pending count
    weeks = _discover_weeks()
    pending_lines = []
    for week_dir in weeks[-5:]:  # Show last 5 weeks
        total, scripted = _count_scripted(week_dir.name)
        pending = total - scripted
        icon = "✅" if pending == 0 else "⏳"
        pending_lines.append(f"{icon} `{week_dir.name}` — {scripted}/{total} scripted")

    if pending_lines:
        embed.add_field(name="Recent Weeks", value="\n".join(pending_lines), inline=False)

    embed.set_footer(text="Nova · Phase 9")
    await interaction.followup.send(embed=embed)


@tree.command(name="nova-list-weeks", description="List all weeks with completion status.")
async def nova_list_weeks(interaction: discord.Interaction):
    await interaction.response.defer()
    await _auto_sync()

    weeks = _discover_weeks()

    if not weeks:
        await interaction.followup.send(
            embed=discord.Embed(title="No Weeks", description="pulse-briefs/ is empty or not synced.", color=EMBED_RED)
        )
        return

    lines = []
    for week_dir in weeks:
        total, scripted = _count_scripted(week_dir.name)
        pending = total - scripted
        icon = "✅" if pending == 0 else "⏳"
        lines.append(f"{icon} `{week_dir.name}` — {scripted}/{total} scripted")

    embed = discord.Embed(
        title=f"Nova Weeks ({len(weeks)} total)",
        description="\n".join(lines),
        color=EMBED_PURPLE,
    )
    embed.set_footer(text="Nova · Phase 9")
    await interaction.followup.send(embed=embed)


@tree.command(name="nova-list-briefs", description="List briefs for a week with scripted status.")
@app_commands.describe(week="Week folder name")
async def nova_list_briefs(interaction: discord.Interaction, week: str):
    await interaction.response.defer()
    await _auto_sync()

    briefs_dir = config.NOVA_QUEUE_REPO_DIR / "pulse-briefs" / week
    if not briefs_dir.exists():
        await interaction.followup.send(
            embed=discord.Embed(
                title="Week Not Found",
                description=f"No briefs folder for `{week}`.",
                color=EMBED_RED,
            )
        )
        return

    scripts_dir = config.NOVA_QUEUE_REPO_DIR / "nova-scripts" / week
    scripted_names = {p.name for p in scripts_dir.glob("*.md")} if scripts_dir.exists() else set()

    briefs = sorted(briefs_dir.glob("*.md"))
    if not briefs:
        await interaction.followup.send(
            embed=discord.Embed(title="No Briefs", description=f"No .md files in `{week}`.", color=EMBED_RED)
        )
        return

    lines = []
    for b in briefs:
        icon = "✅" if b.name in scripted_names else "⏳"
        lines.append(f"{icon} `{b.stem}`")

    # Split into pages if too long
    chunk_size = 30
    chunks = [lines[i:i+chunk_size] for i in range(0, len(lines), chunk_size)]
    description = "\n".join(chunks[0])
    if len(chunks) > 1:
        description += f"\n… and {len(lines) - chunk_size} more"

    embed = discord.Embed(
        title=f"Briefs: {week}",
        description=description,
        color=EMBED_PURPLE,
    )
    embed.set_footer(text=f"{len(briefs)} total · Nova")
    await interaction.followup.send(embed=embed)


@tree.command(name="nova-preview", description="Preview a brief's content (no script generation).")
@app_commands.describe(
    brief_name="Partial or full brief filename",
    week="Week folder (optional)",
)
async def nova_preview(interaction: discord.Interaction, brief_name: str, week: str | None = None):
    await interaction.response.defer()
    await _auto_sync()

    found = _find_brief(brief_name, week)
    if not found:
        await interaction.followup.send(
            embed=discord.Embed(
                title="Brief Not Found",
                description=f"No brief matching `{brief_name}`.",
                color=EMBED_RED,
            )
        )
        return

    week_name, filename = found
    content = _read_brief_file(week_name, filename)

    if not content:
        await interaction.followup.send(
            embed=discord.Embed(title="Empty Brief", description="File is empty.", color=EMBED_RED)
        )
        return

    # Show first 1800 chars
    preview = content[:1800]
    if len(content) > 1800:
        preview += "\n…"

    embed = discord.Embed(
        title=f"Preview: {filename}",
        description=f"```markdown\n{preview}\n```",
        color=EMBED_PURPLE,
    )
    embed.set_footer(text=f"{week_name} · Nova")
    await interaction.followup.send(embed=embed)


# ---------------------------------------------------------------------------
# Group C — Script Management
# ---------------------------------------------------------------------------

@tree.command(name="nova-show", description="Display a generated script's key sections.")
@app_commands.describe(script_name="Partial or full script filename")
async def nova_show(interaction: discord.Interaction, script_name: str):
    await interaction.response.defer()
    await _auto_sync()

    # Try to find the file
    name_lower = script_name.lower().removesuffix(".md")

    script_path: Path | None = None

    # Search nova-scripts/
    scripts_root = config.NOVA_QUEUE_REPO_DIR / "nova-scripts"
    if scripts_root.exists():
        for week_dir in scripts_root.iterdir():
            for f in week_dir.glob("*.md"):
                if name_lower in f.stem.lower():
                    script_path = f
                    break
            if script_path:
                break

    # Fallback: output-queue/
    if not script_path and config.OUTPUT_QUEUE_DIR.exists():
        for f in config.OUTPUT_QUEUE_DIR.glob("*.md"):
            if name_lower in f.stem.lower():
                script_path = f
                break

    if not script_path:
        # Try packaged_scripts.json for rich embed via discord_notifier
        brief_dict = _load_packaged_brief(script_name if script_name.endswith(".md") else script_name + ".md")
        if brief_dict:
            from scripts.reporter.discord_notifier import build_embed
            embed = build_embed(brief_dict)
            await interaction.followup.send(embed=embed)
            return

        await interaction.followup.send(
            embed=discord.Embed(
                title="Script Not Found",
                description=f"No script matching `{script_name}`.",
                color=EMBED_RED,
            )
        )
        return

    content = script_path.read_text(encoding="utf-8")
    preview = content[:1800]
    if len(content) > 1800:
        preview += "\n…"

    embed = discord.Embed(
        title=f"Script: {script_path.name}",
        description=f"```markdown\n{preview}\n```",
        color=EMBED_PURPLE,
    )
    embed.set_footer(text=f"Nova · {script_path.parent.name}")
    await interaction.followup.send(embed=embed)


@tree.command(name="nova-hook-variants", description="Generate hook variants for a brief (LLM call).")
@app_commands.describe(
    brief_name="Partial or full brief filename",
    week="Week folder (optional)",
)
async def nova_hook_variants(interaction: discord.Interaction, brief_name: str, week: str | None = None):
    found = _find_brief(brief_name, week)
    if not found:
        await interaction.response.send_message(
            embed=discord.Embed(
                title="Brief Not Found",
                description=f"No brief matching `{brief_name}`.",
                color=EMBED_RED,
            )
        )
        return

    week_name, filename = found

    await interaction.response.defer()
    await _auto_sync()

    # Load brief dict: prefer packaged metadata, fallback to parsing raw .md
    brief_dict = _load_packaged_brief(filename)
    if not brief_dict:
        raw = _read_brief_file(week_name, filename)
        if not raw:
            await interaction.followup.send(
                embed=discord.Embed(title="Error", description="Could not read brief file.", color=EMBED_RED)
            )
            return
        brief_dict = _parse_brief_md(raw, filename, week_name)

    loop = asyncio.get_event_loop()
    try:
        from scripts.writer.hooks import generate_hooks
        result = await loop.run_in_executor(_executor, lambda: generate_hooks(brief_dict))
    except Exception as exc:
        log.error("Hook generation failed", error=str(exc))
        await interaction.followup.send(
            embed=discord.Embed(
                title="Hook Generation Failed",
                description=f"```\n{exc}\n```",
                color=EMBED_RED,
            )
        )
        return

    best = result.get("best_hook", "—")
    variants = result.get("hook_variants", [])

    embed = discord.Embed(
        title=f"Hook Variants: {filename}",
        description=f"**Best hook:**\n> {best}",
        color=EMBED_PURPLE,
    )
    for i, v in enumerate(variants, 1):
        embed.add_field(
            name=f"Variant {i} (score: {v.get('score', '?')})",
            value=v.get("text", "—"),
            inline=False,
        )
    embed.set_footer(text=f"{week_name} · Nova")
    await interaction.followup.send(embed=embed)


@tree.command(name="nova-export-week", description="Export all scripts for a week as a .txt attachment.")
@app_commands.describe(week="Week folder name")
async def nova_export_week(interaction: discord.Interaction, week: str):
    await interaction.response.defer()
    await _auto_sync()

    scripts_dir = config.NOVA_QUEUE_REPO_DIR / "nova-scripts" / week

    scripts: list[Path] = []
    if scripts_dir.exists():
        scripts = sorted(scripts_dir.glob("*.md"))

    # Also include output-queue files not already found
    if config.OUTPUT_QUEUE_DIR.exists():
        existing_names = {s.name for s in scripts}
        for f in sorted(config.OUTPUT_QUEUE_DIR.glob("*.md")):
            if f.name not in existing_names:
                scripts.append(f)

    if not scripts:
        await interaction.followup.send(
            embed=discord.Embed(
                title="No Scripts Found",
                description=f"No scripts available for `{week}`.",
                color=EMBED_RED,
            )
        )
        return

    parts: list[str] = []
    for script_path in scripts:
        parts.append(f"{'='*60}\n# {script_path.name}\n{'='*60}\n")
        parts.append(script_path.read_text(encoding="utf-8"))
        parts.append("\n\n")

    combined = "".join(parts)
    file_bytes = combined.encode("utf-8")
    file_obj = io.BytesIO(file_bytes)
    attachment = discord.File(file_obj, filename=f"nova-scripts-{week}.txt")

    embed = discord.Embed(
        title=f"Exported: {week}",
        description=f"{len(scripts)} script(s) — {len(file_bytes):,} bytes",
        color=EMBED_GREEN,
    )
    await interaction.followup.send(embed=embed, file=attachment)


# ---------------------------------------------------------------------------
# Group D — Utility
# ---------------------------------------------------------------------------

@tree.command(name="nova-sync", description="Pull latest briefs from git-agents-sync repo.")
async def nova_sync(interaction: discord.Interaction):
    await interaction.response.defer()

    loop = asyncio.get_event_loop()
    try:
        from scripts.ingestor.fetch_briefs import sync_repo
        await loop.run_in_executor(_executor, sync_repo)
        embed = discord.Embed(
            title="Sync Complete",
            description="git-agents-sync repo pulled successfully.",
            color=EMBED_GREEN,
        )
    except Exception as exc:
        log.error("Sync failed", error=str(exc))
        embed = discord.Embed(
            title="Sync Failed",
            description=f"```\n{exc}\n```",
            color=EMBED_RED,
        )

    await interaction.followup.send(embed=embed)


@tree.command(name="nova-help", description="Show all Nova commands and descriptions.")
async def nova_help(interaction: discord.Interaction):
    embed = discord.Embed(
        title="Nova Bot — Commands",
        description="All available slash commands for the Nova pipeline.",
        color=EMBED_PURPLE,
    )

    embed.add_field(
        name="Pipeline (confirm → run)",
        value=(
            "`/nova-run-week <week>` — Full pipeline for a week\n"
            "`/nova-run-brief <brief> [week]` — Single brief\n"
            "`/nova-run-latest` — Most recent week\n"
            "`/nova-dry-run <week>` — No git push / Discord\n"
            "`/nova-regenerate <brief> [week]` — Overwrite existing script"
        ),
        inline=False,
    )
    embed.add_field(
        name="Status & Navigation",
        value=(
            "`/nova-status` — Last run stats + pending count\n"
            "`/nova-list-weeks` — All weeks with ✅/⏳\n"
            "`/nova-list-briefs <week>` — Briefs with ✅/⏳\n"
            "`/nova-preview <brief> [week]` — View brief content"
        ),
        inline=False,
    )
    embed.add_field(
        name="Script Management",
        value=(
            "`/nova-show <script>` — Display generated script\n"
            "`/nova-hook-variants <brief> [week]` — Generate hook variants (LLM)\n"
            "`/nova-export-week <week>` — Download all scripts as .txt"
        ),
        inline=False,
    )
    embed.add_field(
        name="Utility",
        value=(
            "`/nova-sync` — Pull latest briefs from GitHub\n"
            "`/nova-help` — This message"
        ),
        inline=False,
    )
    embed.set_footer(text="Nova · Phase 9 · Pipeline commands require confirmation before running.")
    await interaction.response.send_message(embed=embed)


# ---------------------------------------------------------------------------
# Bot events
# ---------------------------------------------------------------------------

@client.event
async def on_ready():
    await tree.sync()
    log.info("Nova bot ready", user=str(client.user))
    print(f"[Nova] Logged in as {client.user} — slash commands synced.")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    client.run(config.DISCORD_BOT_TOKEN)
