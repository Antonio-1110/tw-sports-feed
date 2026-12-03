"""
TPBL history layer: every official game since the league began (2024-25), in one SQLite file.

  python tpbl/history.py build          # first run: all seasons (~450 games, a few minutes)
  python tpbl/history.py update         # later runs: new games + re-pull the last 7 days (stat corrections)

Tables
  games         one row per game (season, phase, teams, score, date)
  team_games    one row per team per game (score, won, team box score)
  player_games  one row per player per game (box score line)
  game_flow     play-by-play summary per game (lead changes, ties, largest leads, best run, clutch)
Preseason (熱身賽) is never stored, so "TPBL生涯新高" etc. only count official games
(regular season, play-in, playoffs, finals).

Query helpers (used by narrative.py):
  player_bests(db, player_id, before)   best previous single-game values, career and this season
  team_streak(db, team_id, season, before)
  league_records(db, before)
"""
from __future__ import annotations

import json
import os
import pathlib
import sqlite3
import sys
import time
import datetime as dt

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import tpbl_scraper as tpbl  # noqa: E402
import pbp  # noqa: E402

DB_PATH = pathlib.Path(os.environ.get("HISTORY_DB", pathlib.Path(__file__).resolve().parent.parent / "data" / "history.sqlite"))
PHASES = {"熱身賽": "preseason", "例行賽": "regular", "季後挑戰賽": "playin", "季後賽": "playoff", "冠軍賽": "final"}
STAT_COLS = ["pts", "reb", "ast", "stl", "blk", "tov", "tpm", "tpa", "fgm", "fga", "ftm", "fta"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS games(
  game_id INTEGER PRIMARY KEY, season_id INTEGER, phase TEXT, division_id INTEGER,
  gamed_at TEXT, home_id INTEGER, away_id INTEGER, home_key TEXT, away_key TEXT,
  home_pts INTEGER, away_pts INTEGER, venue TEXT, attendance INTEGER, updated_at TEXT);
CREATE TABLE IF NOT EXISTS team_games(
  game_id INTEGER, team_id INTEGER, team_key TEXT, side TEXT, pts INTEGER, opp_pts INTEGER, won INTEGER,
  fgm INTEGER, fga INTEGER, tpm INTEGER, tpa INTEGER, ftm INTEGER, fta INTEGER, reb INTEGER, ast INTEGER,
  stl INTEGER, blk INTEGER, tov INTEGER, PRIMARY KEY(game_id, team_id));
CREATE TABLE IF NOT EXISTS player_games(
  game_id INTEGER, player_id INTEGER, name TEXT, team_id INTEGER, side TEXT, starter INTEGER, secs INTEGER,
  pts INTEGER, reb INTEGER, ast INTEGER, stl INTEGER, blk INTEGER, tov INTEGER,
  tpm INTEGER, tpa INTEGER, fgm INTEGER, fga INTEGER, ftm INTEGER, fta INTEGER,
  PRIMARY KEY(game_id, player_id));
CREATE TABLE IF NOT EXISTS game_flow(game_id INTEGER PRIMARY KEY, json TEXT);
CREATE INDEX IF NOT EXISTS pg_player ON player_games(player_id);
CREATE INDEX IF NOT EXISTS tg_team ON team_games(team_id);
"""


def connect(path=DB_PATH):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    for table in ("player_games", "team_games"):   # full API stat lines (minutes, OREB/DREB, fouls, +/-, PIR, ...)
        cols = {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
        if "extra" not in cols:
            db.execute(f"ALTER TABLE {table} ADD COLUMN extra TEXT")
    return db


def _ma(s):
    try:
        m, a = map(int, str(s).split("/"))
        return m, a
    except ValueError:
        return 0, 0


def _n(v):
    return int(v) if isinstance(v, (int, float)) else 0


def divisions_by_season(season_id):
    """division_id -> phase, via /events/{season_id}/divisions (event id == season id on TPBL)."""
    try:
        return {d["id"]: PHASES.get(d["name"], "other") for d in tpbl.get_json(f"/events/{season_id}/divisions")}
    except tpbl.FetchError:
        return {}


def store_game(db, g, phase, stats, flow):
    """Insert/replace one completed game. `g` = raw game object from /seasons/{id}/games."""
    gid = g["id"]
    h, a = g["home_team"], g["away_team"]
    att = None
    try:
        att = int((g.get("meta") or {}).get("visitors") or 0) or None
    except ValueError:
        pass
    db.execute("REPLACE INTO games VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (gid, g.get("_season_id"), phase, g["division_id"], g["gamed_at"], h["id"], a["id"],
                (h.get("meta") or {}).get("alt_name"), (a.get("meta") or {}).get("alt_name"),
                h["won_score"], a["won_score"], g.get("venue"), att, dt.datetime.utcnow().isoformat()))
    db.execute("DELETE FROM player_games WHERE game_id=?", (gid,))
    for side, team in (("home", h), ("away", a)):
        s = stats[f"{side}_team"]
        t = s["teams"]["total"]
        fgm, fga = _ma(t.get("field_goals")); tpm, tpa = _ma(t.get("three_pointers")); ftm, fta = _ma(t.get("free_throws"))
        db.execute("REPLACE INTO team_games VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (gid, team["id"], (team.get("meta") or {}).get("alt_name"), side, team["won_score"], team["lost_score"],
                    int(team["won_score"] > team["lost_score"]), fgm, fga, tpm, tpa, ftm, fta,
                    _n(t.get("rebounds")), _n(t.get("assists")), _n(t.get("steals")), _n(t.get("blocks")), _n(t.get("turnovers")),
                    json.dumps(t, ensure_ascii=False)))
        for p in s["players"]["total"].values():
            if not (isinstance(p.get("time_on_court"), (int, float)) and p["time_on_court"] > 0):
                continue
            fgm, fga = _ma(p.get("field_goals")); tpm, tpa = _ma(p.get("three_pointers")); ftm, fta = _ma(p.get("free_throws"))
            db.execute("REPLACE INTO player_games VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (gid, p["id"], p["name"], team["id"], side, int(bool(p.get("is_starting"))), _n(p.get("time_on_court")),
                        _n(p.get("score")), _n(p.get("rebounds")), _n(p.get("assists")), _n(p.get("steals")),
                        _n(p.get("blocks")), _n(p.get("turnovers")), tpm, tpa, fgm, fga, ftm, fta,
                        json.dumps({k: v for k, v in p.items() if not isinstance(v, (dict, list))}, ensure_ascii=False)))
    db.execute("REPLACE INTO game_flow VALUES(?,?)", (gid, json.dumps(flow, ensure_ascii=False) if flow else None))


def sync(db, full=False, recent_days=7, pause=0.25, log=print):
    """Fetch completed official games not yet stored (all seasons if full), plus re-pull recent ones."""
    have = {r[0] for r in db.execute("SELECT game_id FROM games")}
    now = dt.datetime.now(tpbl.TZ).replace(tzinfo=None)
    seasons = tpbl.get_json("/seasons")
    n_new = 0
    for season in seasons:
        sid = season["id"]
        if not full and season.get("status") == "COMPLETED" and have:
            continue
        phases = divisions_by_season(sid)
        for g in tpbl.get_json(f"/seasons/{sid}/games"):
            if g["status"] != "COMPLETED":
                continue
            phase = phases.get(g["division_id"], "other")
            if phase == "preseason":
                continue
            recent = (now - dt.datetime.fromisoformat(g["gamed_at"])).days <= recent_days
            if g["id"] in have and not recent:
                continue
            try:
                stats = tpbl.get_json(f"/games/{g['id']}/stats")
                try:
                    flow = pbp.analyze(tpbl.get_json(f"/games/{g['id']}/broadcasts"))
                except tpbl.FetchError:
                    flow = None
            except tpbl.FetchError as e:
                log(f"skip {g['id']}: {e}")
                continue
            g["_season_id"] = sid
            store_game(db, g, phase, stats, flow)
            n_new += g["id"] not in have
            time.sleep(pause)
        db.commit()
        log(f"season {sid}: done")
    db.commit()
    return n_new


# ------------------------------------------------------------------------------- queries
def player_bests(db, player_id, before, season_id=None):
    """Best previous single-game values for a player in official TPBL games before `before`
    (gamed_at string). Returns {'career': {...}, 'season': {...}, 'games': n, 'season_games': n}."""
    out = {}
    cols = ", ".join(f"MAX(pg.{c}) AS {c}" for c in ("pts", "reb", "ast", "stl", "blk", "tpm"))
    q = f"SELECT COUNT(*) AS n, {cols} FROM player_games pg JOIN games g USING(game_id) WHERE pg.player_id=? AND g.gamed_at<?"
    r = db.execute(q, (player_id, before)).fetchone()
    out["games"], out["career"] = r["n"], {k: r[k] for k in r.keys() if k != "n"}
    if season_id is not None:
        r = db.execute(q + " AND g.season_id=?", (player_id, before, season_id)).fetchone()
        out["season_games"], out["season"] = r["n"], {k: r[k] for k in r.keys() if k != "n"}
    return out


def team_streak(db, team_id, before, season_id, phase="regular"):
    """Streak going INTO a game: ('W'|'L', n) over the team's earlier games this season/phase."""
    rows = db.execute("""SELECT tg.won FROM team_games tg JOIN games g USING(game_id)
                         WHERE tg.team_id=? AND g.gamed_at<? AND g.season_id=? AND g.phase=?
                         ORDER BY g.gamed_at DESC""", (team_id, before, season_id, phase)).fetchall()
    if not rows:
        return None, 0
    first = rows[0]["won"]
    n = 0
    for r in rows:
        if r["won"] != first:
            break
        n += 1
    return ("W" if first else "L"), n


def team_longest_streak(db, team_id, season_id, phase="regular", before=None):
    """Longest win streak this season before a game (to say 本季最長)."""
    q = """SELECT tg.won FROM team_games tg JOIN games g USING(game_id)
           WHERE tg.team_id=? AND g.season_id=? AND g.phase=?""" + (" AND g.gamed_at<?" if before else "") + " ORDER BY g.gamed_at"
    args = (team_id, season_id, phase) + ((before,) if before else ())
    best = cur = 0
    for r in db.execute(q, args):
        cur = cur + 1 if r["won"] else 0
        best = max(best, cur)
    return best


def league_records(db, before):
    """TPBL single-game records (official games) before `before`."""
    rec = {}
    for col in ("pts", "reb", "ast", "stl", "blk", "tpm"):
        r = db.execute(f"""SELECT pg.{col} AS v, pg.name, g.gamed_at FROM player_games pg JOIN games g USING(game_id)
                           WHERE g.gamed_at<? ORDER BY pg.{col} DESC LIMIT 1""", (before,)).fetchone()
        rec[f"player_{col}"] = dict(r) if r else None
    for col in ("pts", "tpm"):
        r = db.execute(f"""SELECT tg.{col} AS v, tg.team_key, g.gamed_at FROM team_games tg JOIN games g USING(game_id)
                           WHERE g.gamed_at<? ORDER BY tg.{col} DESC LIMIT 1""", (before,)).fetchone()
        rec[f"team_{col}"] = dict(r) if r else None
    return rec


def game_flow(db, game_id):
    r = db.execute("SELECT json FROM game_flow WHERE game_id=?", (game_id,)).fetchone()
    return json.loads(r["json"]) if r and r["json"] else None


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "update"
    db = connect()
    n = sync(db, full=(cmd == "build"))
    tot = db.execute("SELECT COUNT(*) FROM games").fetchone()[0]
    pg = db.execute("SELECT COUNT(*) FROM player_games").fetchone()[0]
    fl = db.execute("SELECT COUNT(*) FROM game_flow WHERE json IS NOT NULL").fetchone()[0]
    print(f"new games: {n}; total games: {tot}; player lines: {pg}; games with play-by-play: {fl}")
    for r in db.execute("SELECT season_id, phase, COUNT(*) c FROM games GROUP BY 1,2 ORDER BY 1,2"):
        print(" ", dict(r))
    print("records:", json.dumps(league_records(db, "9999"), ensure_ascii=False))
