# 🚀 Nova Agent

**AI-powered viral script generation pipeline for short-form content creators.**

Nova takes content briefs and transforms them into platform-optimized scripts for TikTok, Instagram Reels, and YouTube Shorts — complete with hooks, CTAs, metadata packaging, and automated delivery to Discord.

---

## ✨ Features

- **Full Automation** — From brief ingestion to script delivery in a single command
- **Multi-Platform Scripts** — Generates tailored scripts for TikTok, Instagram, and YouTube Shorts
- **AI-Driven Virality Scoring** — LLM-powered analysis rates briefs and optimizes hooks
- **Hook Variants** — Generates multiple hook options per brief with virality scores
- **Smart Packaging** — Auto-generates titles, descriptions, and hashtags per platform
- **Discord Bot** — 14 slash commands for full pipeline control from Discord
- **Git Integration** — Auto-pushes generated scripts to a GitHub queue repo
- **Retry & Recovery** — Per-phase retries with graceful per-brief failure handling

---

## 🏗️ Architecture

Nova runs as a **7-phase sequential pipeline**, orchestrated by `nova.py`:

```
Ingestor → Analyzer → Writer → Packager → Renderer → Git Push → Discord Notify
```

| Phase | Description |
|-------|-------------|
| **Ingestor** | Clones/pulls the `nova-queue` repo, discovers week folders, parses YAML frontmatter from `.md` briefs |
| **Analyzer** | Scores each brief for virality via LLM, plans durations and word-count targets per platform |
| **Writer** | Generates hooks, tension builders, 3-beat body arcs, peak moments, and CTAs for each platform |
| **Packager** | Creates platform-specific titles, descriptions, and hashtags with virality checks |
| **Renderer** | Assembles final `.md` output files with all platform packages and raw copy-paste scripts |
| **Git Push** | Commits and pushes scripts to the `nova-queue` GitHub repo |
| **Discord Notify** | Sends run summary and top script previews to Discord |

---

## 📁 Project Structure

```
nova-agent/
├── bot.py                  # Discord bot — 14 slash commands
├── nova.py                 # Pipeline orchestrator
├── config.py               # Environment loader & path resolver
├── requirements.txt        # Python dependencies
├── .env.example            # Template for required env vars
│
├── lib/
│   ├── llm_client.py       # Shared OpenRouter API wrapper
│   └── logger.py           # JSONL structured logger with rotation
│
├── scripts/
│   ├── ingestor/           # Brief fetching & parsing
│   ├── analyzer/           # Virality scoring & duration planning
│   ├── writer/             # Hook, arc, CTA, and script generation
│   ├── packager/           # Platform metadata packaging
│   ├── renderer/           # Final file assembly
│   ├── git_agent/          # Git commit & push
│   └── reporter/           # Discord notification embeds
│
├── deploy/
│   ├── setup.sh            # Automated deployment script
│   └── nova-agent.service  # systemd service file
│
└── workspace/              # Runtime data (gitignored)
    ├── nova-queue-repo/    # Cloned GitHub queue repo
    ├── ingested_briefs.json
    ├── analyzed_briefs.json
    ├── generated_scripts.json
    ├── packaged_scripts.json
    ├── run_log.json
    └── output-queue/       # Generated script files
```

---

## ⚡ Quick Start

### Prerequisites

- **Python 3.11+**
- An [OpenRouter](https://openrouter.ai/) API key
- A [Discord bot token](https://discord.com/developers/applications) with slash command permissions
- A GitHub personal access token

### 1. Clone & Install

```bash
git clone https://github.com/OttonielCA/nova-queue.git
cd nova-agent

python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
```

Fill in your `.env`:

```env
OPENROUTER_API_KEY_NOVA="sk-or-v1-..."
GITHUB_TOKEN="ghp_..."
DISCORD_BOT_TOKEN="..."
DISCORD_CHANNEL_ID="..."
NOVA_REPO_URL="https://github.com/YourUser/nova-queue.git"
```

### 3. Verify Configuration

```bash
python config.py
```

This validates all environment variables and displays resolved paths.

### 4. Run the Pipeline

```bash
# Full pipeline for the latest week
python nova.py

# Target a specific week
python nova.py --week week-10_2026-03-07

# Single brief
python nova.py --week week-10_2026-03-07 --brief 94_openai-hallucinations.md

# Dry run (no git push, no Discord)
python nova.py --dry-run

# Run a single phase
python nova.py --phase analyzer --week week-10_2026-03-07
```

### 5. Start the Discord Bot

```bash
python bot.py
```

---

## 🤖 Discord Commands

### Pipeline Control
| Command | Description |
|---------|-------------|
| `/nova-run-week <week>` | Run full pipeline for a specific week |
| `/nova-run-brief <brief> [week]` | Run pipeline for a single brief |
| `/nova-run-latest` | Run pipeline for the most recent week |
| `/nova-dry-run <week>` | Dry run — no git push or Discord notifications |
| `/nova-regenerate <brief> [week]` | Delete existing script and regenerate |

### Status & Navigation
| Command | Description |
|---------|-------------|
| `/nova-status` | Show last run stats and pending brief count |
| `/nova-list-weeks` | List all weeks with completion status |
| `/nova-list-briefs <week>` | List briefs in a week with ✅/⏳ status |
| `/nova-preview <brief> [week]` | Preview brief content without generating |

### Script Management
| Command | Description |
|---------|-------------|
| `/nova-show <script>` | Display a generated script |
| `/nova-hook-variants <brief> [week]` | Generate hook variants with virality scores |
| `/nova-export-week <week>` | Export all scripts as a `.txt` attachment |

### Utility
| Command | Description |
|---------|-------------|
| `/nova-sync` | Pull latest briefs from GitHub |
| `/nova-help` | Show all commands and descriptions |

---

## 🖥️ Deployment (Linux / Raspberry Pi)

The `deploy/` folder includes an automated setup script:

```bash
chmod +x deploy/setup.sh
./deploy/setup.sh
```

This will:
1. Verify `.env` exists
2. Create a Python virtual environment
3. Install dependencies
4. Validate config
5. Install a systemd service
6. Enable and start Nova Agent

**Service management:**

```bash
sudo systemctl status nova-agent
sudo systemctl restart nova-agent
sudo journalctl -u nova-agent -f
```

---

## 🔧 Tech Stack

| Component | Technology |
|-----------|------------|
| Language | Python 3.11+ |
| LLM Provider | [OpenRouter](https://openrouter.ai/) (Claude Haiku 4.5 / Sonnet) |
| Bot Framework | [discord.py](https://discordpy.readthedocs.io/) |
| Git Operations | [GitPython](https://gitpython.readthedocs.io/) |
| Config | python-dotenv |
| HTTP | requests |
| Logging | Custom JSONL structured logger |

---

## 📄 License

This project is proprietary. All rights reserved.
