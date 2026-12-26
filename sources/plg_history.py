"""
PLG history database (data/plg.sqlite): every official game since 2020-21 with quarter scores and
full player box lines, for the stats site.

  python sources/plg_history.py            # incremental: new / recent games only
  python sources/plg_history.py --full     # rebuild every season from scratch (~1,000 games)

Seasons and phases come from the league's own schedule pages; box scores from
/api/boxscore.preciser.php (two/trey/ft = attempts, *_m = made; mins "mm:ss").
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sqlite3
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import plg  # noqa: E402

DB_PATH = pathlib.Path(__file__).resolve().parents[1] / "data" / "plg.sqlite"
FIRST_SEASON = 2020
PHASES = {"regular": "/schedule-regular-season", "playin": "/schedule-play-in", "playoffs": "/schedule-playoffs",
          "finals": "/schedule-finals"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS games(
  game_id INTEGER PRIMARY KEY, season TEXT, phase TEXT, code TEXT, date TEXT, time TEXT,
  home TEXT, away TEXT, home_pts INTEGER, away_pts INTEGER, venue TEXT, attendance INTEGER,
  quarters TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS player_games(
  game_id INTEGER, player_id INTEGER, name TEXT, team TEXT, side TEXT, number TEXT, starter INTEGER, secs INTEGER,
  pts INTEGER, reb INTEGER, oreb INTEGER, dreb INTEGER, ast INTEGER, stl INTEGER, blk INTEGER, tov INTEGER, pf INTEGER,
  fg2m INTEGER, fg2a INTEGER, fg3m INTEGER, fg3a INTEGER, ftm INTEGER, fta INTEGER, eff INTEGER, plus_minus INTEGER,
  extra TEXT, PRIMARY KEY(game_id, player_id, side));
CREATE INDEX IF NOT EXISTS plg_pg_player ON player_games(player_id);
"""


def connect(path=DB_PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def seasons(today=None):
    today = today or dt.date.today()
    last = today.year if today.month >= 7 else today.year - 1
    return [f"{y}-{str(y + 1)[2:]}" for y in range(FIRST_SEASON, last + 1)]


def season_schedule(season, phase):
    start = int(season[:4])
    try:
        html = plg.get(f"{PHASES[phase]}/{season}").text
    except Exception:  # noqa: BLE001  (phase page missing for that season)
        return []
    games = plg.parse_schedule(html, phase)
    for g in games:   # parse_schedule guesses the year from today; fix it from the season
        m = int(g["date"][5:7])
        g["date"] = f"{start if m >= 7 else start + 1}-{g['date'][5:]}"
        g["season"] = season
    return games


def _n(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def _secs(p):
    if p.get("seconds"):
        return _n(p["seconds"])
    try:
        mm, ss = str(p.get("mins") or "0:0").split(":")
        return int(mm) * 60 + int(ss)
    except ValueError:
        return 0


def fingerprint(db, game_id):
    """Everything stored about a game except when it was stored."""
    g = db.execute("SELECT * FROM games WHERE game_id=?", (game_id,)).fetchone()
    return g and (tuple(g)[:-1], [tuple(r) for r in db.execute("SELECT * FROM player_games WHERE game_id=? ORDER BY side, player_id", (game_id,))])


def store(db, g, box):
    """Store a game; True if anything changed. An unchanged game is rolled back, so the daily run doesn't
    commit a new copy of the database for a new timestamp only."""
    db.commit()
    old = fingerprint(db, g["id"])
    _write(db, g, box)
    if fingerprint(db, g["id"]) == old:
        db.rollback()
        return False
    db.commit()
    return True


def _write(db, g, box):
    q = {k: box.get(k) for k in box if k[:1] in ("q", "o") and k.endswith(("_home", "_away"))}
    db.execute("REPLACE INTO games VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (g["id"], g["season"], g["phase"], g.get("code"), g["date"], g["time"], g["home"], g["away"],
                _n(box.get("score_home")), _n(box.get("score_away")), g.get("venue"), g.get("attendance"),
                json.dumps(q), dt.datetime.now().isoformat(timespec="seconds")))
    db.execute("DELETE FROM player_games WHERE game_id=?", (g["id"],))
    for side in ("home", "away"):
        for p in box.get(side, []):
            secs = _secs(p)
            if secs <= 0:
                continue
            db.execute("REPLACE INTO player_games VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (g["id"], _n(p.get("player_id")), p.get("name_alt") or p.get("name"), g[side], side,
                        str(p.get("jersey") or ""), int(bool(p.get("starter"))), secs,
                        _n(p.get("points")), _n(p.get("reb")), _n(p.get("reb_o")), _n(p.get("reb_d")), _n(p.get("ast")),
                        _n(p.get("stl")), _n(p.get("blk")), _n(p.get("turnover")), _n(p.get("pfoul")),
                        _n(p.get("two_m")), _n(p.get("two")), _n(p.get("trey_m")), _n(p.get("trey")),
                        _n(p.get("ft_m")), _n(p.get("ft")), _n(p.get("eff")), _n(p.get("positive")),
                        json.dumps({k: v for k, v in p.items() if k not in ("profile_picture",)}, ensure_ascii=False)))


def check(g, box):
    """Store only boxes that add up: player points = team score for both sides."""
    return all(sum(_n(p.get("points")) for p in box.get(s, [])) == _n(box.get(f"score_{s}")) for s in ("home", "away"))


def sync(full=False, recent_days=10, pause=0.4, log=print):
    if full and DB_PATH.exists():
        DB_PATH.unlink()
    db = connect()
    have = {r[0] for r in db.execute("SELECT game_id FROM games")}
    today = dt.date.today()
    todo_seasons = seasons() if (full or not have) else seasons()[-1:]
    added, bad = 0, []
    for season in todo_seasons:
        for phase in PHASES:
            games = season_schedule(season, phase)
            for g in games:
                if g["status"] != "COMPLETED":
                    continue
                recent = (today - dt.date.fromisoformat(g["date"])).days <= recent_days
                if g["id"] in have and not recent:
                    continue
                try:
                    box = plg.box(g["id"], "total")
                except Exception as e:  # noqa: BLE001
                    bad.append((g["id"], repr(e)[:80]))
                    continue
                if box.get("match_status") not in (None, "complete") or not check(g, box):
                    bad.append((g["id"], "box incomplete or does not add up"))
                    continue
                added += store(db, g, box)
                time.sleep(pause)
            db.commit()
            log(f"{season} {phase}: {len(games)} listed")
    n = db.execute("SELECT COUNT(*) FROM games").fetchone()[0]
    log(f"PLG history: {added} games new or changed, {n} total; skipped {len(bad)}: {bad[:10]}")
    return n


if __name__ == "__main__":
    sync(full="--full" in sys.argv)
