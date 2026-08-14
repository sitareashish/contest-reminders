# contest-reminders

Syncs upcoming Codeforces / LeetCode / AtCoder / CodeChef contests into a
dedicated **"Contests"** list in macOS Reminders, once a day, automatically.
You then use Apple's built-in Reminders widget to see them on your desktop
or Notification Center — no custom widget code needed.

## How it works

- `sync_contests.py` fetches upcoming contests (next 30 days by default)
  from each platform's API and rewrites the "Contests" Reminders list from
  scratch each run (so it never accumulates duplicates or stale/cancelled
  contests).
- Each reminder's **due date** is the contest start time, with an alarm set
  for that same moment. The reminder's notes contain the duration and a
  link to the contest.
- A `launchd` agent (`com.ashishsitare.contestreminders`) runs it daily at
  8:00 AM and once immediately whenever it's (re)loaded.

## Add the widget

1. Right-click the Desktop (macOS 14+) or open Notification Center → Edit Widgets.
2. Search for **Reminders**, pick a size, and configure it to show the
   **"Contests"** list.

## Files

- `sync_contests.py` — the sync script, runnable standalone (`python3 sync_contests.py`).
- `com.ashishsitare.contestreminders.plist` — the launchd job definition.
- `install.sh` — copies the plist to `~/Library/LaunchAgents` and loads it.
- `logs/` — stdout/stderr from each run.

## Useful commands

```bash
# Run a sync manually right now
python3 ~/contest-reminders/sync_contests.py

# Check the job is loaded
launchctl print gui/$(id -u)/com.ashishsitare.contestreminders

# Uninstall
launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/com.ashishsitare.contestreminders.plist
rm ~/Library/LaunchAgents/com.ashishsitare.contestreminders.plist
```

## Notes / limitations

- The first time it runs, macOS will ask for permission for
  "python3"/AppleScript to control Reminders — approve it, otherwise syncs
  will silently fail to write (fetch still works, only the Reminders write
  fails).
- LeetCode and AtCoder have no official public API, so those two sources
  use an unofficial GraphQL query and an HTML scrape of the official
  contests page, respectively. If those platforms change their site/API,
  `fetch_leetcode()` or `fetch_atcoder()` in `sync_contests.py` may need
  small updates — each fetch function fails independently and just logs a
  warning, so one breaking never stops the others.
- Since the list is fully rebuilt each run, marking a reminder "done" or
  deleting it manually won't stick — it reappears on the next sync as long
  as the contest is still upcoming and within the 30-day window. Change
  `WINDOW_DAYS` in `sync_contests.py` to adjust the horizon.
