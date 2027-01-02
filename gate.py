"""
Decide whether a results run is needed right now (standard library only, runs before installing anything).

Window per game (Taiwan time):
  opens   at tip-off + 2h
  closes  at tip-off + 3h, plus 15 min for every overtime period detected (cap tip-off + 6h)
  ends early once the game is rendered (state/posted_results.json)
A rendered result that Instagram has not accepted yet (not in state/published_ig.json) also keeps the gate
open, for up to MAX_ATTEMPTS failed tries (state/publish_attempts.json).
Catch-up mode (--catchup): any unposted game that started 2–36 h ago counts, for the morning runs
that rescue games GitHub's scheduler skipped.

  python gate.py [--catchup] [--with-stories]   -> prints the pending games; exit 0 if any, 1 if none
--with-stories also opens the gate when an upcoming game's story is due (story_timing.py); only the
first check of a run uses it, so a run's 10-minute results loop doesn't keep going for a story.
Reads state/schedule_cache.json, written by pipeline.py (results and stories runs).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
TZ = dt.timezone(dt.timedelta(hours=8))
OPEN_AFTER = dt.timedelta(hours=2)
BASE_CLOSE = dt.timedelta(hours=3)
PER_OT = dt.timedelta(minutes=15)
HARD_CAP = dt.timedelta(hours=6)
MAX_ATTEMPTS = 6          # failed publish tries before a result stops keeping the run alive (about an hour)
MAX_AGE_DAYS = 2          # as in publish.py


def _json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def overtimes(e):
    """Number of OT periods played so far (0 if unknown)."""
    try:
        if e["league"] == "tpbl":
            s = _json(f"https://api.tpbl.basketball/api/games/{e['id']}/stats")
            return max(0, len(s["home_team"]["teams"]["rounds"]) - 4)
        if e["league"] == "plg":
            d = _json(f"https://pleagueofficial.com/api/boxscore.preciser.php?id={e['id']}&away_tab=total&home_tab=total")["data"]
            return sum(1 for k in ("ot1_home", "ot2_home", "ot3_home") if d.get(k) not in (None, "-", ""))
    except Exception:  # noqa: BLE001
        pass
    return 0


def pending(now, catchup=False):
    cache = json.loads((ROOT / "state" / "schedule_cache.json").read_text())
    posted_p = ROOT / "state" / "posted_results.json"
    posted = {str(x) for x in json.loads(posted_p.read_text())} if posted_p.exists() else set()
    out = []
    for e in cache:
        if e["key"] in posted:
            continue
        start = dt.datetime.fromisoformat(e["start"]).replace(tzinfo=TZ)
        if now < start + OPEN_AFTER:
            continue
        if catchup:
            if now - start <= dt.timedelta(hours=36):
                out.append((e, "catch-up"))
            continue
        close = start + BASE_CLOSE + (dt.timedelta(minutes=30) if e["league"] in ("tpvl", "tvl") else dt.timedelta(0))  # 5-set matches run ~2.5 h
        if now > close and now < start + HARD_CAP and e["league"] not in ("tpvl", "tvl"):
            ot = overtimes(e)
            close = min(start + BASE_CLOSE + ot * PER_OT, start + HARD_CAP)
        if now <= close:
            out.append((e, f"window until {close:%H:%M}"))
    return out


def unpublished(now):
    """Result folders still waiting to be published."""
    if os.environ.get("IG_PUBLISH", "on").strip().lower() not in ("on", "true", "1", "yes"):
        return []                                         # posting is paused: nothing to wait for
    pub_p, att_p = ROOT / "state" / "published_ig.json", ROOT / "state" / "publish_attempts.json"
    if not pub_p.exists():
        return []
    done = set(json.loads(pub_p.read_text()))
    attempts = json.loads(att_p.read_text()) if att_p.exists() else {}
    oldest = now.astimezone(TZ).date() - dt.timedelta(days=max(MAX_AGE_DAYS, int(os.environ.get("LOOKBACK_DAYS") or 0)))
    out = []
    for f in sorted((ROOT / "outputs" / "results").glob("*")):
        if f.name in done or not (f / "data.json").exists() or (f / "CHECK_FAILED.txt").exists():
            continue
        date = json.loads((f / "data.json").read_text(encoding="utf-8"))["date"]
        if dt.date.fromisoformat(date) >= oldest and attempts.get(f.name, 0) < MAX_ATTEMPTS:
            out.append(f.name)
    return out


def story_due(now):
    import story_timing
    cache = json.loads((ROOT / "state" / "schedule_cache.json").read_text())
    pub_p = ROOT / "state" / "published_stories.json"
    published = {str(x) for x in json.loads(pub_p.read_text())} if pub_p.exists() else set()
    return story_timing.any_due_from_cache(cache, now.astimezone(TZ).replace(tzinfo=None), published)


if __name__ == "__main__":
    catchup = "--catchup" in sys.argv
    waiting = unpublished(dt.datetime.now(TZ))
    for name in waiting:
        print(f"pending {name} (rendered, not published yet)")
    try:
        p = pending(dt.datetime.now(TZ), catchup)
        if not p and not waiting and "--with-stories" in sys.argv:
            e = story_due(dt.datetime.now(TZ))
            if e:
                print(f"story due for {e['key']} (tip-off {e['start']})")
                sys.exit(0)
    except FileNotFoundError:
        print("no schedule cache yet -> run")
        sys.exit(0)
    for e, why in p:
        print(f"pending {e['key']} {e['league']} tip-off {e['start']} ({why})")
    if not p and not waiting:
        print("no game in its results window")
    sys.exit(0 if p or waiting else 1)
