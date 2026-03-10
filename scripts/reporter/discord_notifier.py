"""
scripts/reporter/discord_notifier.py — Phase 7: build Discord embeds and send.
No LLM calls. One embed per brief. 0.5s sleep between sends (Discord courtesy).
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import config
import lib.logger as log
import discord


def _github_url(brief: dict) -> str:
    base = config.NOVA_REPO_URL.rstrip("/").removesuffix(".git")
    return f"{base}/blob/main/nova-scripts/{brief['week_folder']}/{brief['brief_filename']}"


def build_embed(brief: dict) -> discord.Embed:
    """Build a Discord embed for one brief."""
    tiktok_tags = " ".join(
        f"#{t}" for t in brief["platforms"]["tiktok"]["hashtags"][:5]
    )
    insta_tags = " ".join(
        f"#{t}" for t in brief["platforms"]["instagram"]["hashtags"][:5]
    )
    yt_tags = ", ".join(brief["platforms"]["youtube"]["tags"][:5])
    stats = (
        f"Pulse: {brief['score']} · "
        f"Virality: {brief['virality_score']} · "
        f"Niche: {brief['niche']} · "
        f"Emotion: {brief['dominant_emotion']} · "
        f"~{brief['script']['duration_sec']}s"
    )

    embed = discord.Embed(
        title=brief["title"],
        url=_github_url(brief),
        description=brief["best_hook"],
        color=0x9B59B6,
    )
    embed.add_field(name="TikTok", value=tiktok_tags or "—", inline=False)
    embed.add_field(name="Instagram", value=insta_tags or "—", inline=False)
    embed.add_field(name="YouTube", value=yt_tags or "—", inline=False)
    embed.add_field(name="Stats", value=stats, inline=False)
    embed.set_footer(text=f"{brief['week_folder']} · Nova")

    return embed


async def notify(briefs: list[dict]) -> tuple[int, int]:
    """
    Send one embed per brief to DISCORD_CHANNEL_ID.
    Returns (sent_count, failed_count).
    """
    client = discord.Client(intents=discord.Intents.default())
    await client.login(config.DISCORD_BOT_TOKEN)
    channel = await client.fetch_channel(int(config.DISCORD_CHANNEL_ID))

    sent, failed = 0, 0
    for brief in briefs:
        try:
            embed = build_embed(brief)
            await channel.send(embed=embed)
            sent += 1
            log.info("Embed sent", filename=brief["brief_filename"])
            await asyncio.sleep(0.5)
        except Exception as exc:
            log.error(
                "Failed to send embed — skipping",
                filename=brief["brief_filename"],
                error=str(exc),
            )
            failed += 1

    await client.close()
    return sent, failed
