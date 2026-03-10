#!/usr/bin/env bash
set -e

# Resolve project root from this script's location (deploy/../)
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
SERVICE_NAME="nova-agent"
SERVICE_FILE="$SCRIPT_DIR/nova-agent.service"
VENV_DIR="$PROJECT_DIR/venv"
ENV_FILE="$PROJECT_DIR/.env"

echo "==> Nova Agent setup"
echo "    Project dir : $PROJECT_DIR"
echo ""

# ── 1. Verify .env exists ──────────────────────────────────────────────────────
if [ ! -f "$ENV_FILE" ]; then
    echo "ERROR: .env not found at $ENV_FILE"
    echo ""
    echo "Create it with the following variables before running setup:"
    echo ""
    echo "  OPENROUTER_API_KEY_NOVA=<your key>"
    echo "  GITHUB_TOKEN=<your token>"
    echo "  DISCORD_BOT_TOKEN=<your token>"
    echo "  DISCORD_CHANNEL_ID=<channel id>"
    echo "  NOVA_REPO_URL=https://github.com/OttonielCA/git-agents-sync.git"
    echo ""
    echo "Then run:  chmod 600 $ENV_FILE"
    exit 1
fi
echo "==> [1/6] .env found"

# ── 2. Create venv if missing ──────────────────────────────────────────────────
if [ ! -d "$VENV_DIR" ]; then
    echo "==> [2/6] Creating Python venv..."
    python3 -m venv "$VENV_DIR"
else
    echo "==> [2/6] venv already exists, skipping"
fi

# ── 3. Install / upgrade requirements ─────────────────────────────────────────
echo "==> [3/6] Installing requirements..."
"$VENV_DIR/bin/pip" install --quiet --upgrade pip
"$VENV_DIR/bin/pip" install --quiet -r "$PROJECT_DIR/requirements.txt"
echo "    Done."

# ── 4. Verify config loads ─────────────────────────────────────────────────────
echo "==> [4/6] Verifying config..."
cd "$PROJECT_DIR"
"$VENV_DIR/bin/python" config.py
echo "    Config OK."

# ── 5. Install systemd service file ───────────────────────────────────────────
echo "==> [5/6] Installing systemd service..."
sudo cp "$SERVICE_FILE" /etc/systemd/system/${SERVICE_NAME}.service
sudo chmod 644 /etc/systemd/system/${SERVICE_NAME}.service

# ── 6. Enable and start the service ───────────────────────────────────────────
echo "==> [6/6] Enabling and starting nova-agent..."
sudo systemctl daemon-reload
sudo systemctl enable ${SERVICE_NAME}.service
sudo systemctl restart ${SERVICE_NAME}.service

# ── Final status ───────────────────────────────────────────────────────────────
echo ""
echo "============================================================"
echo " Nova Agent is running."
echo "============================================================"
echo ""
sudo systemctl status ${SERVICE_NAME}.service --no-pager -l
echo ""
echo "Useful commands:"
echo "  sudo systemctl status  nova-agent"
echo "  sudo systemctl restart nova-agent"
echo "  sudo journalctl -u nova-agent -f"
echo "  tail -f $PROJECT_DIR/workspace/nova.log"
