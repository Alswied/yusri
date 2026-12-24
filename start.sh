#!/bin/sh
# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
# Starts everything with one command: ./start.sh
cd "$(dirname "$0")" || exit 1
# Where the AI runs: this computer's Ollama, or another computer's when OLLAMA_URL says so, as in
# OLLAMA_URL=http://192.168.1.50:11434 ./start.sh (the app reads the same setting).
OLLAMA_URL="${OLLAMA_URL:-http://127.0.0.1:11434}"
OLLAMA_URL="${OLLAMA_URL%/}"
export OLLAMA_URL
case "$OLLAMA_URL" in http://127.0.0.1:*|http://localhost:*) OWN_OLLAMA=1 ;; *) OWN_OLLAMA=0 ;; esac
running() { curl -s -m 2 "$OLLAMA_URL/api/version" >/dev/null; }
missing() {
  printf '\n  Yusri needs %s, and it is not installed on this computer.\n  %s\n  Then open a new Terminal and run ./start.sh again.\n\n' "$1" "$2"
  exit 1
}
case "$(uname -s)" in
  Linux) OLLAMA_HOW="Install it with: curl -fsSL https://ollama.com/install.sh | sh" ;;
  *) OLLAMA_HOW="Get it from https://ollama.com/download and open it once." ;;
esac
step() { printf '\n%s %s\n' "$1" "$2"; }  # every slow part says what it is doing, never a silent wait

step "1/4" "Checking what Yusri needs..."
command -v curl >/dev/null 2>&1 || missing curl "Install it with your system's package manager."
[ "$OWN_OLLAMA" = 1 ] && { command -v ollama >/dev/null 2>&1 || missing Ollama "$OLLAMA_HOW"; }  # another computer's Ollama needs none here

# Runs on the first start, and again when an update changes what the app depends on.
if ! cmp -s pyproject.toml .venv/.installed; then
  command -v uv >/dev/null 2>&1 || missing uv "Install it with: curl -LsSf https://astral.sh/uv/install.sh | sh"
  step "2/4" "Installing Yusri's parts. The first time this takes a few minutes; uv shows its progress below."
  uv venv -q --allow-existing --python 3.12 .venv && VIRTUAL_ENV=.venv uv pip install -e . || exit 1
  cp pyproject.toml .venv/.installed
else
  step "2/4" "Yusri's parts are installed."
fi

# The family's model, or for a new home the one that fits this computer's memory (the app picks the same).
MODEL="$(.venv/bin/python -m household.models 2>/dev/null || echo qwen3.5:4b)"
step "3/4" "Starting the AI (Ollama)..."
if ! running && [ "$OWN_OLLAMA" = 1 ]; then
  open -a Ollama 2>/dev/null || (ollama serve >/dev/null 2>&1 &)
  for _ in 1 2 3 4 5 6 7 8 9 10; do sleep 1; running && break; done
fi
if ! running; then
  step "4/4" "No AI model check: Ollama isn't running at $OLLAMA_URL."
  echo "Yusri will open, but receipts and Ask won't work until Ollama is running there."
elif [ "$OWN_OLLAMA" = 0 ]; then
  if curl -s -m 5 "$OLLAMA_URL/api/tags" | grep -q "\"$MODEL\""; then step "4/4" "The AI model $MODEL is ready on $OLLAMA_URL."
  else step "4/4" "$MODEL isn't on $OLLAMA_URL yet."; echo "Open More → Settings → AI model in Yusri and install a model there, or run ollama pull $MODEL on that computer."; fi
elif ! ollama list 2>/dev/null | grep -q "$MODEL"; then
  step "4/4" "Downloading the AI model $MODEL, about 3 GB. This happens once; the progress is shown below."
  ollama pull "$MODEL" || echo "The download didn't finish. Yusri will open, but receipts and Ask won't work until it does. Run ./start.sh to try again."
else
  step "4/4" "The AI model $MODEL is ready."
fi

# HTTPS, if the family chose it (P2): Secure at home on More → Settings → Where your data lives starts Caddy, and Remote access on
# More → Settings → Connected features starts Tailscale Serve. Plain HTTP keeps working beside them either way.
HTTPS_MODE=off
TAILSCALE=off
PLAN="$(.venv/bin/python -m household https 2>/dev/null)"
while IFS='=' read -r key value; do
  case "$key" in  # only these names, each value taken as plain text
    HTTPS_MODE|TAILSCALE|HOUSEHOLD_SITES|HOUSEHOLD_UPSTREAM|HOUSEHOLD_CADDY_DATA|HTTPS_PORT|CADDYFILE|DATA_DIR) eval "$key=\$value" ;;
  esac
done <<PLAN_END
$PLAN
PLAN_END
CADDY_PID=
if [ "$HTTPS_MODE" = caddy ]; then
  # The local way: Caddy's own certificate authority. No accounts, no internet.
  if command -v caddy >/dev/null 2>&1; then
    export HOUSEHOLD_SITES HOUSEHOLD_UPSTREAM HOUSEHOLD_CADDY_DATA
    caddy run --config "$CADDYFILE" --adapter caddyfile >"$DATA_DIR/caddy.log" 2>&1 &
    CADDY_PID=$!
    echo "HTTPS is on, with this computer's own certificate (Caddy, no internet needed), on port $HTTPS_PORT."
    if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q "Status: active" && ! ufw status 2>/dev/null | grep -q "^$HTTPS_PORT\b"; then
      echo "If phones keep loading on https, this computer's firewall may block port $HTTPS_PORT: see HTTPS in the user guide."
    fi
  else
    echo "Secure at home is on, but Caddy isn't installed, so Yusri opens on plain HTTP at home."
    echo "Install Caddy once (https://caddyserver.com/docs/install, or your system's package manager), then run ./start.sh again."
  fi
fi
if [ "$TAILSCALE" = on ]; then
  # A connected feature: needs the internet and a Tailscale account. Switched on by an admin on More → Settings → Connected features.
  if command -v tailscale >/dev/null 2>&1 && tailscale serve --bg "http://$HOUSEHOLD_UPSTREAM" >/dev/null 2>&1; then
    touch "$DATA_DIR/tailscale-serve"
    echo "Tailscale Serve is on (needs internet): open Yusri at this computer's Tailscale name, https://<name>.<tailnet>.ts.net"
  else
    echo "Remote access is on, but Tailscale Serve didn't start. Is Tailscale installed and signed in? Yusri opens at home only."
  fi
elif [ -n "$DATA_DIR" ] && [ -f "$DATA_DIR/tailscale-serve" ] && command -v tailscale >/dev/null 2>&1; then
  tailscale serve --https=443 off >/dev/null 2>&1  # switched off: stop what Yusri started there, nothing else
  rm -f "$DATA_DIR/tailscale-serve"
fi

echo "Starting Yusri..."
if [ -z "$CADDY_PID" ]; then
  exec .venv/bin/python -m household
fi
trap 'kill "$CADDY_PID" 2>/dev/null' EXIT INT TERM  # Caddy stops with Yusri
.venv/bin/python -m household
