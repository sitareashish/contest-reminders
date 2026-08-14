#!/usr/bin/env python3
"""
Fetch upcoming programming contests (Codeforces, LeetCode, AtCoder, CodeChef)
and sync them into a dedicated "Contests" list in macOS Reminders.

Add the built-in "Reminders" widget to your desktop/Notification Center and
point it at the "Contests" list to get a live-updating widget of upcoming
contests, refreshed daily by a launchd job (see install.sh).
"""

import json
import re
import ssl
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

REMINDERS_LIST = "Contests"
WINDOW_DAYS = 30  # only sync contests starting within this many days
TIMEOUT = 15
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) contest-reminders-script"

try:
    import certifi
    _SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    _SSL_CTX = ssl.create_default_context()


def _get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=TIMEOUT, context=_SSL_CTX) as resp:
        return resp.read()


def fetch_codeforces():
    try:
        data = json.loads(_get("https://codeforces.com/api/contest.list"))
        contests = []
        for c in data.get("result", []):
            if c.get("phase") != "BEFORE":
                continue
            start = datetime.fromtimestamp(c["startTimeSeconds"], tz=timezone.utc)
            contests.append({
                "platform": "Codeforces",
                "name": c["name"],
                "start": start,
                "duration_min": c["durationSeconds"] // 60,
                "url": f"https://codeforces.com/contests/{c['id']}",
            })
        return contests
    except Exception as e:
        print(f"[warn] Codeforces fetch failed: {e}", file=sys.stderr)
        return []


def fetch_leetcode():
    try:
        query = {"query": "query { allContests { title titleSlug startTime duration } }"}
        body = json.dumps(query).encode()
        req = urllib.request.Request(
            "https://leetcode.com/graphql",
            data=body,
            headers={"Content-Type": "application/json", "User-Agent": UA},
        )
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=_SSL_CTX) as resp:
            data = json.loads(resp.read())
        now = datetime.now(tz=timezone.utc)
        contests = []
        for c in data.get("data", {}).get("allContests", []):
            start = datetime.fromtimestamp(c["startTime"], tz=timezone.utc)
            if start <= now:
                continue
            contests.append({
                "platform": "LeetCode",
                "name": c["title"],
                "start": start,
                "duration_min": c["duration"] // 60,
                "url": f"https://leetcode.com/contest/{c['titleSlug']}",
            })
        return contests
    except Exception as e:
        print(f"[warn] LeetCode fetch failed: {e}", file=sys.stderr)
        return []


def fetch_codechef():
    try:
        data = json.loads(_get("https://www.codechef.com/api/list/contests/all"))
        contests = []
        for c in data.get("future_contests", []):
            start = datetime.fromisoformat(c["contest_start_date_iso"])
            end = datetime.fromisoformat(c["contest_end_date_iso"])
            duration_min = int((end - start).total_seconds() // 60)
            contests.append({
                "platform": "CodeChef",
                "name": c["contest_name"],
                "start": start.astimezone(timezone.utc),
                "duration_min": duration_min,
                "url": f"https://www.codechef.com/{c['contest_code']}",
            })
        return contests
    except Exception as e:
        print(f"[warn] CodeChef fetch failed: {e}", file=sys.stderr)
        return []


def fetch_atcoder():
    try:
        html = _get("https://atcoder.jp/contests/").decode("utf-8", errors="ignore")
        idx = html.find("Upcoming Contests")
        end = html.find("<h3>", idx + 10) if idx != -1 else -1
        section = html[idx:end] if idx != -1 and end != -1 else html
        row_re = re.compile(
            r"iso=(\d{8}T\d{4}).*?"
            r'<a href="/contests/([\w-]+)">([^<]+)</a>.*?'
            r'<td class="text-center">(\d{2}:\d{2})</td>',
            re.S,
        )
        contests = []
        for m in row_re.finditer(section):
            iso, slug, name, dur = m.groups()
            start_jst = datetime.strptime(iso, "%Y%m%dT%H%M").replace(
                tzinfo=timezone(timedelta(hours=9))
            )
            h, mi = dur.split(":")
            contests.append({
                "platform": "AtCoder",
                "name": name.strip(),
                "start": start_jst.astimezone(timezone.utc),
                "duration_min": int(h) * 60 + int(mi),
                "url": f"https://atcoder.jp/contests/{slug}",
            })
        return contests
    except Exception as e:
        print(f"[warn] AtCoder fetch failed: {e}", file=sys.stderr)
        return []


def escape_applescript(text):
    return text.replace("\\", "\\\\").replace('"', '\\"')


def applescript_date_block(var_name, dt_local):
    return (
        f"set {var_name} to current date\n"
        f"set year of {var_name} to {dt_local.year}\n"
        f"set month of {var_name} to {dt_local.month}\n"
        f"set day of {var_name} to {dt_local.day}\n"
        f"set hours of {var_name} to {dt_local.hour}\n"
        f"set minutes of {var_name} to {dt_local.minute}\n"
        f"set seconds of {var_name} to 0\n"
    )


def build_applescript(contests):
    lines = [
        'tell application "Reminders"',
        f'    if not (exists list "{REMINDERS_LIST}") then',
        f'        make new list with properties {{name:"{REMINDERS_LIST}"}}',
        "    end if",
        f'    tell list "{REMINDERS_LIST}"',
        "        delete every reminder",
        "    end tell",
        "end tell",
    ]
    for i, c in enumerate(contests):
        local_start = c["start"].astimezone()
        title = escape_applescript(f"[{c['platform']}] {c['name']}")
        hours, mins = divmod(c["duration_min"], 60)
        body = escape_applescript(
            f"Duration: {hours}h {mins}m\n{c['url']}"
        )
        var = f"d{i}"
        lines.append(applescript_date_block(var, local_start))
        lines.append('tell application "Reminders"')
        lines.append(f'    tell list "{REMINDERS_LIST}"')
        lines.append(
            f'        make new reminder with properties '
            f'{{name:"{title}", body:"{body}", due date:{var}, remind me date:{var}}}'
        )
        lines.append("    end tell")
        lines.append("end tell")
    return "\n".join(lines)


def main():
    now = datetime.now(tz=timezone.utc)
    horizon = now + timedelta(days=WINDOW_DAYS)

    all_contests = (
        fetch_codeforces() + fetch_leetcode() + fetch_atcoder() + fetch_codechef()
    )
    upcoming = sorted(
        (c for c in all_contests if now < c["start"] <= horizon),
        key=lambda c: c["start"],
    )

    print(f"Found {len(upcoming)} upcoming contests within {WINDOW_DAYS} days:")
    for c in upcoming:
        print(f"  [{c['platform']:9s}] {c['start'].astimezone():%Y-%m-%d %H:%M %Z}  {c['name']}")

    script = build_applescript(upcoming)
    result = subprocess.run(
        ["osascript", "-e", script], capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"[error] osascript failed:\n{result.stderr}", file=sys.stderr)
        sys.exit(1)
    print(f'Synced {len(upcoming)} reminders into the "{REMINDERS_LIST}" list.')


if __name__ == "__main__":
    main()
