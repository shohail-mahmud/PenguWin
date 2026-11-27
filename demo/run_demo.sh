#!/usr/bin/env bash
# Temporary, simulated interactive GUI demo. Do not expose on public networks:
# clients can control the virtual display. Not a replacement for Windows tests.
set -euo pipefail
cd "$(dirname "$0")/.."
export PORT="${PORT:-8080}"
export DISPLAY="${DISPLAY:-:100}"
for executable in Xvfb xdotool import python3; do
  command -v "$executable" >/dev/null || { echo "Missing $executable" >&2; exit 1; }
done
if command -v fc-cache >/dev/null; then
  mkdir -p "$HOME/.local/share/fonts"
  cp assets/fonts/Quicksand.ttf "$HOME/.local/share/fonts/PenguWin-Quicksand.ttf"
  fc-cache "$HOME/.local/share/fonts" >/dev/null 2>&1 || true
fi
Xvfb "$DISPLAY" -screen 0 1240x820x24 -nolisten tcp &
xpid=$!
cleanup() { kill "$xpid" "${gpid:-}" 2>/dev/null || true; }
trap cleanup EXIT INT TERM
sleep 2
kill -0 "$xpid" || { echo "X display failed to start" >&2; exit 1; }
python3 main.py --mock &
gpid=$!
python3 -u demo/web_demo.py
