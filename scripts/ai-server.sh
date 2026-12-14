#!/bin/sh
# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Makes this Mac or Linux computer an AI server for Yusri, after asking before each step:
#   sh ai-server.sh 192.168.1.5         Yusri's computer's address is the only input
#   sh ai-server.sh --off               switch everything back off, as it was before
# Add --yes to answer every question with yes. Yusri serves this script too, so the AI server needs only one line:
#   curl -fsSL http://192.168.1.5:8080/api/ai-server/script.sh | sh -s -- 192.168.1.5
#
# Steps: Ollama installed, Ollama listening on the network, only Yusri's computer let in through the firewall,
# a model downloaded. What was there before is saved, so --off can put it back. Nothing is sent anywhere.

set -eu

PORT=11434
MODEL="${YUSRI_MODEL:-qwen3.5:4b}"
ROOT="${YUSRI_ROOT:-}"                # tests: a folder standing in for /
SYSTEM="${YUSRI_SYSTEM:-$(uname -s)}"  # Darwin or Linux
YES=0
OFF=0
ADDRESS=""

for arg in "$@"; do
  case "$arg" in
    --yes|-y) YES=1 ;;
    --off) OFF=1 ;;
    -h|--help) sed -n '5,11p' "$0"; exit 0 ;;
    *) ADDRESS="$arg" ;;
  esac
done

say() { printf '%s\n' "$*"; }

# This computer's own address on the home network, to type into Yusri (empty if it can't tell).
my_address() {
  if [ "$SYSTEM" = Darwin ]; then
    ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || true
  else
    hostname -I 2>/dev/null | awk '{print $1}' || true
  fi
}

# The Ollama app on a Mac reads OLLAMA_HOST only when it starts, so it is quit and opened again, and it is given the
# address to listen on directly: an app opened from a terminal can carry that terminal's old OLLAMA_HOST otherwise.
# The app ignores a polite quit request at times, so it is stopped, then opened, and the script waits for it.
restart_mac_ollama() {  # restart_mac_ollama 0.0.0.0:11434 (the network) or 127.0.0.1:11434 (only this Mac)
  osascript -e 'quit app "Ollama"' 2>/dev/null || true
  sleep 1
  pkill -x Ollama 2>/dev/null || true
  pkill -f "ollama serve" 2>/dev/null || true
  sleep 1
  open -a Ollama --env "OLLAMA_HOST=$1" 2>/dev/null || say "Open Ollama again from Applications."
  tries=0
  until lsof -nP -iTCP:"$PORT" -sTCP:LISTEN > /dev/null 2>&1; do
    tries=$((tries + 1))
    [ "$tries" -ge 20 ] && break
    sleep 1
  done
}

# Does Ollama on this computer listen on every address (not only on itself)? Checked, never assumed.
open_on_network() {
  lsof -nP -iTCP:"$PORT" -sTCP:LISTEN 2>/dev/null | grep -q -E '[*]:|0[.]0[.]0[.]0:|[[]::[]]:'
}

# Does this OLLAMA_HOST listen on every address? Switching off never puts such a value back.
open_to_all() {
  case "$1" in 0.0.0.0*|:*|"[::]"*|"*"*) return 0 ;; *) return 1 ;; esac
}

# Wait until Ollama answers again after a restart, at most about 20 seconds.
wait_for_ollama() {
  tries=0
  until ollama list > /dev/null 2>&1; do
    tries=$((tries + 1))
    [ "$tries" -ge 20 ] && return 0
    sleep 1
  done
}
fail() { printf 'ai-server: %s\n' "$*" >&2; exit 2; }

ask() {  # ask "Question?" -> yes or no
  [ "$YES" = 1 ] && return 0
  printf '%s [y/N] ' "$1"
  read -r answer < /dev/tty || answer=""
  case "$answer" in y|Y|yes|j|J|ja) return 0 ;; *) return 1 ;; esac
}

# Root runs as is; otherwise the system steps use sudo. Tests run in a folder of their own.
if [ -n "$ROOT" ] || [ "$(id -u)" = 0 ]; then SUDO=""; else SUDO="sudo"; fi

# Only an IPv4 address on the home network: 10/8, 172.16/12, 192.168/16 or 100.64/10. Never a public one, because this
# address is the only one the firewall lets reach Ollama, which has no password.
home_address() {
  case "$1" in *[!0-9.]*|'') return 1 ;; esac
  old_ifs=$IFS; IFS=.
  # shellcheck disable=SC2086
  set -- $1
  IFS=$old_ifs
  [ $# = 4 ] || return 1
  for octet in "$@"; do
    [ -n "$octet" ] && [ "$octet" -le 255 ] 2>/dev/null || return 1
  done
  [ "$1" = 10 ] && return 0
  [ "$1" = 192 ] && [ "$2" = 168 ] && return 0
  [ "$1" = 172 ] && [ "$2" -ge 16 ] && [ "$2" -le 31 ] && return 0
  [ "$1" = 100 ] && [ "$2" -ge 64 ] && [ "$2" -le 127 ] && return 0
  return 1
}

if [ "$SYSTEM" = Darwin ]; then
  STATE="${YUSRI_STATE:-$HOME/.yusri-ai-server}"
else
  STATE="${YUSRI_STATE:-$ROOT/etc/yusri-ai-server.conf}"
fi
DROPIN_DIR="$ROOT/etc/systemd/system/ollama.service.d"
DROPIN="$DROPIN_DIR/yusri.conf"

write_state() {  # the address and what OLLAMA_HOST was before, so --off can put it back
  printf 'ADDRESS=%s\nOLD_HOST=%s\n' "$1" "$2" | $SUDO tee "$STATE" > /dev/null
}

# --- Switching off ---------------------------------------------------------------------------------------------------
if [ "$OFF" = 1 ]; then
  if [ ! -f "$STATE" ] && [ "$SYSTEM" = Darwin ]; then
    # No setup by this script, but Ollama may still be open to the network (by hand, or an earlier setup): close it.
    if ! open_on_network; then say "Nothing to switch off: Ollama listens only on this Mac."; exit 0; fi
    ask "Ollama is open to the network. Close it, so it listens only on this Mac?" || exit 0
    launchctl unsetenv OLLAMA_HOST
    $SUDO pfctl -a com.apple/yusri -F all 2>/dev/null || true
    say "Restarting Ollama..."
    restart_mac_ollama "127.0.0.1:$PORT"
    if open_on_network; then
      say "Ollama is still open to the network. In the Ollama app, open Settings, turn off Expose Ollama to the network,"
      say "then quit Ollama and open it again."
    else
      say "Done. Ollama listens only on this Mac again. On Yusri's AI model page, choose This computer."
    fi
    exit 0
  fi
  [ -f "$STATE" ] || fail "nothing to switch off: this computer wasn't set up by this script"
  ADDRESS=$(sed -n 's/^ADDRESS=//p' "$STATE")
  OLD_HOST=$(sed -n 's/^OLD_HOST=//p' "$STATE")
  ask "Stop Ollama listening on the network and remove the firewall rule for $ADDRESS?" || exit 0
  if [ "$SYSTEM" = Darwin ]; then
    if [ -n "$OLD_HOST" ] && ! open_to_all "$OLD_HOST"; then launchctl setenv OLLAMA_HOST "$OLD_HOST"; else launchctl unsetenv OLLAMA_HOST; fi
    $SUDO pfctl -a com.apple/yusri -F all 2>/dev/null || true
    say "Restarting Ollama..."
    if [ -n "$OLD_HOST" ] && ! open_to_all "$OLD_HOST"; then restart_mac_ollama "$OLD_HOST"; else restart_mac_ollama "127.0.0.1:$PORT"; fi
    if open_on_network; then
      say "Ollama is still open to the network. In the Ollama app, open Settings, turn off Expose Ollama to the network,"
      say "then quit Ollama and open it again."
    else
      say "Done. Ollama listens only on this Mac again."
    fi
  else
    $SUDO rm -f "$DROPIN"
    rmdir "$DROPIN_DIR" 2>/dev/null || true
    $SUDO systemctl daemon-reload
    $SUDO systemctl restart ollama
    if command -v ufw > /dev/null 2>&1; then
      $SUDO ufw delete allow from "$ADDRESS" to any port "$PORT" proto tcp || true
    fi
    say "Done. Ollama listens only on this computer again."
  fi
  $SUDO rm -f "$STATE"
  say "On Yusri's AI model page, choose This computer."
  exit 0
fi

# --- Setting up ------------------------------------------------------------------------------------------------------
[ -n "$ADDRESS" ] || fail "give Yusri's computer's address, such as: sh ai-server.sh 192.168.1.5"
home_address "$ADDRESS" || fail "$ADDRESS is not an address on a home network (such as 192.168.x.x or 10.x.x.x), so it is refused"

if ! command -v ollama > /dev/null 2>&1; then
  if [ "$SYSTEM" = Darwin ]; then
    fail "Ollama isn't installed. Download it from https://ollama.com/download, open it once, then run this again"
  fi
  ask "Ollama isn't installed. Install it now with the official script from ollama.com?" || fail "Ollama is needed"
  curl -fsSL https://ollama.com/install.sh | sh
fi

# What was there before is saved first, once: a second run keeps the first run's old value.
if [ -f "$STATE" ]; then
  OLD_HOST=$(sed -n 's/^OLD_HOST=//p' "$STATE")
elif [ "$SYSTEM" = Darwin ]; then
  OLD_HOST=$(launchctl getenv OLLAMA_HOST 2>/dev/null || true)
  if open_to_all "$OLD_HOST"; then OLD_HOST=""; fi  # already open to the network (an earlier setup): --off closes it
else
  OLD_HOST=""  # Linux: only our own setting file is added, and --off removes just that
fi
write_state "$ADDRESS" "$OLD_HOST"

if [ "$SYSTEM" = Darwin ]; then
  if ask "Let Ollama listen on the network (OLLAMA_HOST=0.0.0.0:$PORT, until the Mac restarts)?"; then
    launchctl setenv OLLAMA_HOST "0.0.0.0:$PORT"
    say "Restarting Ollama..."
    restart_mac_ollama "0.0.0.0:$PORT"
    say "This lasts until the Mac restarts; the Ollama app's own Expose Ollama to the network setting lasts longer."
  fi
  if ask "Let only $ADDRESS reach Ollama's port $PORT (a firewall rule, until the Mac restarts)?"; then
    printf 'pass in quick proto tcp from %s to any port %s\nblock in quick proto tcp from ! 127.0.0.1 to any port %s\n' \
      "$ADDRESS" "$PORT" "$PORT" | $SUDO pfctl -a com.apple/yusri -f -
    $SUDO pfctl -E 2>/dev/null || true
  fi
else
  if ask "Let Ollama listen on the network (a setting for the ollama service, then a restart)?"; then
    $SUDO mkdir -p "$DROPIN_DIR"
    printf '[Service]\nEnvironment="OLLAMA_HOST=0.0.0.0:%s"\n' "$PORT" | $SUDO tee "$DROPIN" > /dev/null
    $SUDO systemctl daemon-reload
    $SUDO systemctl restart ollama
  fi
  if command -v ufw > /dev/null 2>&1; then
    if ask "Let only $ADDRESS reach Ollama's port $PORT through ufw?"; then
      $SUDO ufw allow from "$ADDRESS" to any port "$PORT" proto tcp
      say "If ufw isn't on yet, allow ssh if you use it, then turn it on with: sudo ufw enable"
    fi
  else
    say "No ufw here: in your firewall, let only $ADDRESS reach port $PORT. Ollama has no password."
  fi
fi

if ollama list 2>/dev/null | grep -q "^$MODEL[[:space:]]"; then
  say "The model $MODEL is already here."
elif ask "Download the model $MODEL (about 3 GB)?"; then
  wait_for_ollama
  ollama pull "$MODEL"
fi

ME=$(my_address)
say ""
say "Done. In Yusri, on the AI model page, tap Find AI servers, or type this address and tap Check:"
say "    ${ME:-(see your network settings)}"
say "To switch it all off again, paste the Switch it off line from that page."
