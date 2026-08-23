#!/bin/bash
# Kestrel: open the dashboard. Starts the bot if it is not already running,
# and installs the login agent the first time it is double-clicked.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT" || exit 1

PORT="$(grep -E '^port' config.toml 2>/dev/null | tr -dc '0-9')"
PORT="${PORT:-8765}"
URL="http://127.0.0.1:${PORT}"

alive() { curl -sf -m 2 "${URL}/api/state" >/dev/null 2>&1; }

fail() {
  echo ""
  echo "Kestrel could not start."
  echo "$1"
  echo ""
  if [ -f logs/kestrel.log ]; then
    echo "Last 20 log lines:"
    tail -n 20 logs/kestrel.log
  fi
  echo ""
  echo "This window is staying open so you can read the above."
  exit 1
}

if ! alive; then
  if [ ! -f .env ]; then
    fail "There is no .env file. Copy .env.example to .env and put your Telegram bot token and chat id in it."
  fi

  # The dependencies live in ./.venv, not in the system python3. Installing the
  # login agent with the wrong interpreter writes a plist that cannot import
  # ccxt, which under KeepAlive crash-loops at every login while install itself
  # reports success.
  PY="$ROOT/.venv/bin/python"
  [ -x "$PY" ] || PY="python3"
  if ! "$PY" -c 'import ccxt' >/dev/null 2>&1; then
    fail "The Python at ${PY} cannot import ccxt. Create the virtualenv and install the dependencies:
  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"
  fi

  echo "Starting Kestrel..."
  "$PY" -m kestrel install || fail "Could not install the login agent."
  launchctl kickstart -k "gui/$(id -u)/com.kestrel.bot" >/dev/null 2>&1

  for _ in $(seq 1 20); do
    alive && break
    sleep 0.5
  done

  alive || fail "The bot started but the dashboard never answered on ${URL}."
fi

open "$URL"

# Success only: close this Terminal window so a double-click leaves no debris.
osascript -e 'tell application "Terminal" to close (every window whose name contains "Kestrel.command")' >/dev/null 2>&1 &
exit 0
