"""
Volleyball history database (data/volley.sqlite): every finished TPVL and TVL 企業排球聯賽 match
the league sites still show, with set scores and player points.

  python sources/volley_history.py            # incremental: new matches + the last few days again
  python sources/volley_history.py --full     # walk both sites from the first match (~700 pages)

TVL match pages are numbered (/game/<id> men, /wgame/<id> women, first season 2021-22). TPVL lists
all its match pages in /sitemap.xml (first season 2025-26). Dates always come from the match page.
A match is stored only if its set scores agree with a finished 3-set win.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import sqlite3
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import tpvl  # noqa: E402
import tvl  # noqa: E402
from bs4 import BeautifulSoup  # noqa: E402

DB_PATH = pathlib.Path(__file__).resolve().parents[1] / "data" / "volley.sqlite"
TVL_GAP = 15          # this many empty ids in a row = past the last match
SCHEMA = """
CREATE TABLE IF NOT EXISTS games(
  league TEXT, game_id TEXT, season TEXT, phase TEXT, date TEXT, time TEXT,
  home TEXT, away TEXT, home_sets INTEGER, away_sets INTEGER, sets TEXT,
  venue TEXT, attendance INTEGER, updated_at TEXT, PRIMARY KEY(league, game_id));
CREATE TABLE IF NOT EXISTS player_games(
  league TEXT, game_id TEXT, side TEXT, team TEXT, number INTEGER, name TEXT, position TEXT,
  pts INTEGER, attack INTEGER, block INTEGER, ace INTEGER, extra TEXT,
  PRIMARY KEY(league, game_id, side, number, name));
CREATE INDEX IF NOT EXISTS vg_date ON games(date);
CREATE INDEX IF NOT EXISTS vp_name ON player_games(name);
"""


def connect(path=None):
    path = pathlib.Path(path or DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def season_of(date):
    y, m = int(date[:4]), int(date[5:7])
    y = y if m >= 7 else y - 1
    return f"{y}-{str(y + 1)[2:]}"


def valid(sets, home_sets, away_sets):
    """A finished match: someone won 3 sets, nobody more, and every set has a winner."""
    return (max(home_sets, away_sets) == 3 and min(home_sets, away_sets) < 3
            and len(sets) == home_sets + away_sets and all(s["home"] != s["away"] for s in sets))


def tvl_game(gid, gender):
    html = tvl.get(f"/{'wgame' if gender == 'women' else 'game'}/{gid}")
    m = tvl.parse_match(html, gid)
    if not m.get("date"):
        return None
    text = re.sub(r"\s+", " ", BeautifulSoup(html, "html.parser").get_text(" "))
    ph = re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} .{2,40}?(例行賽|季後賽|挑戰賽|總冠軍賽|總決賽)", text)
    m["phase"] = ph.group(1) if ph else None
    players = [dict(side=s, team=m[f"{s}_name"], number=p["number"], name=re.sub(r"\s*\(C\)$", "", p["name"]), position=p["position"], pts=p["points"],
                    attack=p["attack"], block=p["block"], ace=p["ace"], extra=None)
               for s in ("home", "away") for p in m["players"][s]]
    return dict(league=f"tvl-{gender}", game_id=str(gid), date=m["date"], time=m["time"], home=m["home_name"], away=m["away_name"],
                home_sets=m["home_sets"], away_sets=m["away_sets"], sets=m["sets"], venue=m["venue_name"], attendance=None,
                phase=m["phase"], final=m["is_final"], players=players)


def tpvl_game(slug):
    html = tpvl.get(f"/matches/{slug}")
    soup = BeautifulSoup(html, "html.parser")
    st = soup.find(attrs={"data-field": "start_time"})
    status = soup.find(attrs={"data-field": "status"})
    comp = soup.find(attrs={"data-taxonomy": "competition"}) or soup.find(attrs={"data-taxonomy": True})
    if not st:
        return None
    m = tpvl.parse_match(html, slug)
    when = st["data-value"]
    players = [dict(side=s, team=m[f"{s}_name"], number=p["jersey_number"], name=p["name"], position=p["position"], pts=p["points"],
                    attack=p["attack_points"], block=p["block_points"], ace=p["serve_points"],
                    extra=json.dumps({k: v for k, v in p.items() if v}, ensure_ascii=False))
               for s in ("home", "away") for p in m["players"].get(s, [])]
    return dict(league="tpvl", game_id=slug, date=when[:10], time=when[11:16], home=m["home_name"], away=m["away_name"],
                home_sets=m["home_sets"], away_sets=m["away_sets"], sets=m["sets"], venue=m["venue_name"], attendance=m["attendance"],
                phase=comp.get("data-term") if comp else None,
                final=m["is_final"] and status is not None and status.get("data-value") == "final", players=players)


def fingerprint(db, key):
    """Everything stored about a match except when it was stored."""
    g = db.execute("SELECT * FROM games WHERE league=? AND game_id=?", key).fetchone()
    return g and (tuple(g)[:-1], [tuple(r) for r in db.execute(
        "SELECT * FROM player_games WHERE league=? AND game_id=? ORDER BY side, number, name", key)])


def store(db, g):
    """Store a match; an unchanged one is rolled back, so the database file (and git) only changes with the data."""
    db.commit()
    key = (g["league"], g["game_id"])
    old = fingerprint(db, key)
    _write(db, g, key)
    if fingerprint(db, key) == old:
        db.rollback()
        return False
    db.commit()
    return True


def _write(db, g, key):
    db.execute("REPLACE INTO games VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (*key, season_of(g["date"]), g["phase"], g["date"], g["time"], g["home"], g["away"], g["home_sets"], g["away_sets"],
                json.dumps([[s["home"], s["away"]] for s in g["sets"]]), g["venue"], g["attendance"],
                dt.datetime.now().isoformat(timespec="seconds")))
    db.execute("DELETE FROM player_games WHERE league=? AND game_id=?", key)
    for p in g["players"]:
        db.execute("REPLACE INTO player_games VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                   (*key, p["side"], p["team"], p["number"], p["name"], p["position"], p["pts"], p["attack"], p["block"], p["ace"], p["extra"]))


def _take(db, fetch, label, bad):
    """Fetch one match and store it if it is finished and adds up. Returns the parsed match or None."""
    try:
        g = fetch()
    except Exception as e:  # noqa: BLE001  (one broken page must not stop the walk)
        bad.append((label, repr(e)[:80]))
        return None
    if g and g["final"]:
        if valid(g["sets"], g["home_sets"], g["away_sets"]):
            store(db, g)
        else:
            bad.append((label, "sets do not add up"))
    return g


def sync(full=False, recent_days=5, pause=0.4, log=print, db=None):
    db = db or connect()
    today = dt.date.today()
    fresh = (today - dt.timedelta(days=recent_days)).isoformat()
    keep = {(r[0], r[1]) for r in db.execute("SELECT league, game_id FROM games WHERE date < ?", (fresh,))} if not full else set()
    before, bad = db.execute("SELECT COUNT(*) FROM games").fetchone()[0], []

    # current season from the schedule; older ids only when they are not stored yet
    sched = {}
    try:
        for g in tvl.schedule("all"):
            sched[(f"tvl-{g['gender']}", str(g["id"]))] = g
    except Exception as e:  # noqa: BLE001
        bad.append(("tvl schedule", repr(e)[:80]))
    have_tvl = db.execute("SELECT COUNT(*) FROM games WHERE league LIKE 'tvl-%'").fetchone()[0]
    if full or not have_tvl:
        for gender in ("men", "women"):
            gap, gid = 0, 0
            while gap < TVL_GAP:
                gid += 1
                if (f"tvl-{gender}", str(gid)) in keep:
                    gap = 0
                    continue
                g = _take(db, lambda: tvl_game(gid, gender), f"tvl-{gender}-{gid}", bad)
                gap = 0 if g else gap + 1
                time.sleep(pause)
            db.commit()
    else:
        for (league, gid), g in sched.items():
            if g["status"] == "final" and (league, gid) not in keep:
                _take(db, lambda: tvl_game(int(gid), g["gender"]), f"{league}-{gid}", bad)
                time.sleep(pause)

    try:
        if full or not db.execute("SELECT COUNT(*) FROM games WHERE league='tpvl'").fetchone()[0]:
            slugs = sorted(set(re.findall(r"/matches/(20[^\"<\s]+)", tpvl.get("/sitemap.xml"))))
            slugs = [s for s in slugs if not re.match(r"\d{4}-\d\d-\d\d", s) or s[:10] <= today.isoformat()]
        else:
            slugs = [m["slug"] for m in tpvl.schedule() if m["status"] == "final"]
    except Exception as e:  # noqa: BLE001
        slugs = []
        bad.append(("tpvl list", repr(e)[:80]))
    for slug in slugs:
        if ("tpvl", slug) in keep:
            continue
        _take(db, lambda: tpvl_game(slug), f"tpvl-{slug}", bad)
        time.sleep(pause)
    db.commit()
    total = db.execute("SELECT COUNT(*) FROM games").fetchone()[0]
    log(f"volley history: +{total - before} matches, {total} total" + (f"; problems: {bad}" if bad else ""))
    return db


if __name__ == "__main__":
    sync(full="--full" in sys.argv)
    for r in connect().execute("SELECT league, season, COUNT(*), MIN(date), MAX(date) FROM games GROUP BY 1, 2 ORDER BY 1, 2"):
        print(" ", *r)
