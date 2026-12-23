"""
When each upcoming-game story goes up (standard library only, so gate.py can use it too).

A story is published LEAD (23 h) before tip-off, rendered from data fetched at that moment, so the
records on it are current. It stays up 24 h, i.e. until 1 h after tip-off.
Leagues with stories: STORY_LEAGUES (TPBL, PLG, TPVL; the TVL corporate league has none).

  due window   tip-off - 23 h  ...  tip-off - LATEST (1 h)   (a late timer still gets it out)
  hold         while either team is in a game that started less than WAIT (4 h) ago and is not
               final yet: its record would change minutes after posting. After WAIT, post anyway.
"""
from __future__ import annotations

import datetime as dt

LEAD = dt.timedelta(hours=23)
LATEST = dt.timedelta(hours=1)
WAIT = dt.timedelta(hours=4)
STORY_LEAGUES = ("tpbl", "plg", "tpvl")


def start_of(g):
    return dt.datetime.fromisoformat(f"{g['date']}T{g['time']}")


def in_window(start, now):
    return start - LEAD <= now <= start - LATEST


def teams(g):
    return {g["home"]["key"], g["away"]["key"]}


def plan(items, now, published):
    """items: upcoming (not completed) games with date/time/home/away keys, as from tpbl.preview_items.
    Returns (due, held): lists of (game, note)."""
    due, held = [], []
    for g in items:
        key = str(g["game_id"])
        start = start_of(g)
        if key in published or not in_window(start, now):
            continue
        busy = [x for x in items if x["game_id"] != g["game_id"] and teams(x) & teams(g)
                and start_of(x) <= now < start_of(x) + WAIT]
        if busy:
            b = busy[0]
            held.append((g, f"waiting for {b['away']['key']} vs {b['home']['key']} ({b['date']} {b['time']}) to finish"))
        else:
            due.append((g, f"post now (tip-off {g['date']} {g['time']})"))
    return due, held


def any_due_from_cache(cache, now, published):
    """For gate.py: is any STORY_LEAGUES game's story window open and the story not published yet?
    cache: state/schedule_cache.json entries {key, league, start}."""
    for e in cache:
        if e.get("league") not in STORY_LEAGUES or str(e["key"]) in published:
            continue
        if in_window(dt.datetime.fromisoformat(e["start"]), now):
            return e
    return None
