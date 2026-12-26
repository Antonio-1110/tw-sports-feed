"""
Plan the home server's runs from the game schedule (standard library only).

The laptop no longer wakes up every 10 minutes. Instead:
  * a daily run (09:10, server/tick.sh daily) refreshes state/schedule_cache.json, catches up any
    missed game, and calls this script;
  * this script writes ~/.config/systemd/user/tw-sports-games.timer with one trigger for each
    moment something is due in the next HORIZON hours:
      results  tip-off + 2 h (when gate.py's window opens). That run keeps checking every 10 minutes
               until the game is posted or its window closes (scripts/run_job.sh results loop).
      stories  tip-off - 23 h, then hourly for STORY_RETRIES more hours: a story is held while either
               team is still playing (story_timing.py). STORY_LEAGUES only (TPBL, PLG, TPVL).
Every run re-plans at the end, so a game moved during the day is picked up by the next run.

  python plan.py           -> print the plan
  python plan.py --write   -> also write the timer unit; exit 1 if nothing is due (no unit written)
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys

import gate
import story_timing

ROOT = pathlib.Path(__file__).resolve().parent
TZ = dt.timezone(dt.timedelta(hours=8))
HORIZON = dt.timedelta(hours=36)        # daily run every 24 h, plus a margin if one is missed
STORY_RETRIES = 5
UNIT = pathlib.Path.home() / ".config" / "systemd" / "user" / "tw-sports-games.timer"


def triggers(cache, now, posted=frozenset(), published=frozenset()):
    """Sorted list of (naive Taiwan datetime, reason) between now and now + HORIZON."""
    end = now + HORIZON
    out = {}
    for e in cache:
        start = dt.datetime.fromisoformat(e["start"])
        if str(e["key"]) not in posted:
            t = start + gate.OPEN_AFTER
            if now < t <= end:
                out.setdefault(t, []).append(f"result {e['key']}")
        if e.get("league") in story_timing.STORY_LEAGUES and str(e["key"]) not in published:
            first = start - story_timing.LEAD
            for h in range(STORY_RETRIES + 1):
                t = first + dt.timedelta(hours=h)
                if now < t <= end and t <= start - story_timing.LATEST:
                    out.setdefault(t, []).append(f"story {e['key']}" + (f" (retry {h})" if h else ""))
    return sorted((t, ", ".join(r)) for t, r in out.items())


def unit_text(plan):
    lines = [
        "# Written by plan.py on every run: do not edit by hand.",
        "[Unit]",
        "Description=tw-sports-feed: runs at game-result and story times",
        "",
        "[Timer]",
    ]
    lines += [f"OnCalendar={t:%Y-%m-%d %H:%M}:00 Asia/Taipei" for t, _ in plan]
    lines += ["AccuracySec=1s", "Persistent=true", "", "[Install]", "WantedBy=timers.target", ""]
    return "\n".join(lines)


def _load(name, default):
    p = ROOT / "state" / name
    return json.loads(p.read_text()) if p.exists() else default


if __name__ == "__main__":
    now = dt.datetime.now(TZ).replace(tzinfo=None, second=0, microsecond=0)
    plan = triggers(_load("schedule_cache.json", []), now,
                    {str(x) for x in _load("posted_results.json", [])},
                    {str(x) for x in _load("published_stories.json", [])})
    for t, why in plan:
        print(f"{t:%a %m-%d %H:%M}  {why}")
    if not plan:
        print("nothing due in the next", HORIZON)
    if "--write" in sys.argv:
        if not plan:
            sys.exit(1)
        UNIT.parent.mkdir(parents=True, exist_ok=True)
        UNIT.write_text(unit_text(plan))
        print("wrote", UNIT)
