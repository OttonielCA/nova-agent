# 🚀 Nova Agent

**AI-powered viral script generation pipeline for short-form content creators.**

Nova takes content briefs and transforms them into platform-optimized scripts for TikTok, Instagram Reels, and YouTube Shorts — complete with hooks, CTAs, metadata packaging, and automated delivery to Discord.

---

## ✨ Features

- **Full Automation** — From brief ingestion to script delivery in a single command
- **Multi-Platform Scripts** — Generates tailored scripts for TikTok, Instagram, and YouTube Shorts
- **AI-Driven Virality Scoring** — LLM-powered analysis rates briefs and optimizes hooks
- **Hook Variants** — Generates multiple hook options per brief with virality scores
- **Visual Scene Subdivision** — Splits long script sections into 3–10 second visual beats for dopamine-paced video generation; each beat maps to one video clip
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
| **Ingestor** | Clones/pulls the `git-agents-sync` repo, discovers week folders, parses YAML frontmatter from `.md` briefs |
| **Analyzer** | Scores each brief for virality via LLM, plans durations and word-count targets per platform |
| **Writer** | Generates hooks, tension builders, 3-beat body arcs, peak moments, and CTAs; subdivides long sections into 3–10 second `visual_scenes` for video generation |
| **Packager** | Creates platform-specific titles, descriptions, and hashtags with virality checks |
| **Renderer** | Assembles final `.md` output files with `visual_scenes` YAML frontmatter, inline beat markers in the Full Script, and all platform packages |
| **Git Push** | Commits and pushes scripts to the `git-agents-sync` GitHub repo |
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
    ├── git-agents-sync-repo/    # Cloned GitHub queue repo
    ├── ingested_briefs.json
    ├── analyzed_briefs.json
    ├── generated_scripts.json
    ├── packaged_scripts.json
    ├── run_log.json
    └── output-queue/       # Generated script files
```

---

## 🎬 Visual Scene Subdivision

Each script section (`HOOK`, `TENSION`, `BODY`, `PEAK`, `CTA`) is automatically subdivided into **3–10 second visual beats** — one video generation call per beat.

Long sections like `BODY` (often 20–26 seconds) are split on sentence boundaries using the same word-rate timing math that drives `timed_scenes`. Short sections that already fit within 10 seconds remain a single scene.

### Output: `visual_scenes`

`timed_scenes` (section-level) is preserved. `visual_scenes` (cut-level) is added alongside it:

**Frontmatter YAML:**
```yaml
timed_scenes:
  - section: BODY
    start_sec: 10.8
    end_sec: 38.6
visual_scenes:
  - section: BODY
    scene_index: 0
    start_sec: 10.8
    end_sec: 20.7
    text: "Type any topic into Claude. Thirty seconds later, a full slide deck downloads..."
  - section: BODY
    scene_index: 1
    start_sec: 20.7
    end_sec: 30.6
    text: "Not fine for a client. Now open Gamma. Type the same topic..."
  - section: BODY
    scene_index: 2
    start_sec: 30.6
    end_sec: 38.6
    text: "Eight out of ten — every time. Gamma has seventy million users..."
```

**Full Script inline markers** (sections with >1 beat):
```
[BODY | 0:11–0:39]
  ▸ [0:11–0:21] Type any topic into Claude. Thirty seconds later, a full slide deck downloads...
  ▸ [0:21–0:31] Not fine for a client. Now open Gamma. Type the same topic...
  ▸ [0:31–0:39] Eight out of ten — every time. Gamma has seventy million users...

[HOOK | 0:00–0:03]
3 AI tools turn zero slides into pro decks instantly.
```

Sections already within the 3–10 second window (`HOOK`, `TENSION`, `CTA`) show no beat markers — their text is unchanged.

### Files Involved

| File | Change |
|------|--------|
| `scripts/writer/timing.py` | `_split_sentences()`, `subdivide_section()`, `calculate_visual_scenes()` |
| `scripts/writer/script_engine.py` | Calls `calculate_visual_scenes()`, stores result in script dict |
| `scripts/renderer/md_renderer.py` | Renders `visual_scenes` YAML block, inline beat markers, and ElevenLabs beat breaks |

---

## 🎙️ ElevenLabs Visual Beat Breaks

The **ElevenLabs Ready** section in each rendered script injects `<break time="0.2s"/>` tags at every visual beat boundary within sections that span more than one beat.

### Why

ElevenLabs speaks at its own natural pace. Without audio cues at visual cut points, a 29-second `BODY` section is one unbroken take — the video editor has no audio anchor at the `0:17`, `0:25`, `0:33` beat boundaries. The short break doubles as a breathing pause for the narrator and a sync marker for the video assembly.

### What it looks like

```
...First, open Claude Cowork, type your topic... <break time="0.2s"/> Fine for internal check-ins... <break time="0.2s"/> Type a prompt, and in sixty seconds... <break time="0.2s"/> Eight to fifteen dollars a month... <break time="0.8s"/> The third tool combines deep research...
```

- **Single-beat sections** (`HOOK`, `TENSION`, `PEAK`, `CTA`): no change
- **Multi-beat sections** (`BODY`): one `<break time="0.2s"/>` between each beat
- **Section breaks** (`0.7s`, `0.5s`, `0.8s`, `0.6s`): unchanged between sections

Beat text is sourced directly from `visual_scenes` — no re-splitting at render time.

---

## ⚡ Quick Start

### Prerequisites

- **Python 3.11+**
- An [OpenRouter](https://openrouter.ai/) API key
- A [Discord bot token](https://discord.com/developers/applications) with slash command permissions
- A GitHub personal access token

### 1. Clone & Install

```bash
git clone https://github.com/OttonielCA/nova-agent.git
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
NOVA_REPO_URL="https://github.com/YourUser/git-agents-sync.git"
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

## 🐛 Known Fixes

### Discord embed field truncation (`bot.py`)

Discord enforces a **1024-character limit** on embed field values. The pipeline result embed was using a `1500`-char limit for failure output, which caused a `400 Bad Request` when long stack traces were returned.

**Fix:** The output field is now capped at `1016` chars on failure (1024 minus 8 for the ` ```\n...\n``` ` code block markers) and `500` chars on success. The last N characters of the output are shown, prioritizing the most recent (and most relevant) log lines.

Affected: `_build_run_embed()` in `bot.py`.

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

This project is licensed under the [MIT License](LICENSE).
