#!/bin/bash
# Installs the daily launchd job that keeps the "Contests" Reminders list in sync.
set -euo pipefail

PLIST_NAME="com.ashishsitare.contestreminders.plist"
SRC="$(cd "$(dirname "$0")" && pwd)/$PLIST_NAME"
DEST="$HOME/Library/LaunchAgents/$PLIST_NAME"

mkdir -p "$HOME/Library/LaunchAgents"
cp "$SRC" "$DEST"

# Unload any previous copy, then load the fresh one (also runs it once immediately).
launchctl bootout "gui/$(id -u)" "$DEST" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$DEST"
launchctl enable "gui/$(id -u)/com.ashishsitare.contestreminders"

echo "Installed. It will run daily at 8:00 AM and once now."
echo "Logs: $(dirname "$0")/logs/sync.log and sync.err.log"
