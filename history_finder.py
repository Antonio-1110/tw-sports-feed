"""
Find post ideas in the history databases (data/history.sqlite TPBL, data/plg.sqlite, data/volley.sqlite).
Reads only; it never renders or posts anything.

  python history_finder.py                        # best "on this day" ideas for the next 7 days
  python history_finder.py --days 14 --top 5
  python history_finder.py --records              # best single-game marks per league
  python history_finder.py --versus plg 勇士 領航猿  # past meetings of two teams
  ... --json                                      # same, as JSON

An idea is a dict: kind, league, date (of the game), score (how notable, higher is better), title, text,
game_id, and facts (the numbers a post would print). Add a finder by returning more of these.
Only stored official games count, so say "PLG" or "TPBL" with a record, never "career".
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "tpbl")]
from angles import TEAM_SHORT  # noqa: E402

TZ = dt.timezone(dt.timedelta(hours=8))
LEAGUES = {"tpbl": "TPBL", "plg": "PLG", "tpvl": "TPVL", "tvl-men": "企業聯賽男子組", "tvl-women": "企業聯賽女子組"}
FINALS = {"final", "finals", "總冠軍賽", "總決賽"}
STATS = {"pts": "分", "reb": "籃板", "ast": "助攻", "tpm": "記三分", "stl": "抄截", "blk": "阻攻"}      # after a number
STAT_NAME = {"pts": "得分", "reb": "籃板", "ast": "助攻", "tpm": "三分球", "stl": "抄截", "blk": "阻攻"}
TOP_POINTS = 25          # a scoring night this high on the league's list is still worth telling
VOLLEY_STATS = {"pts": "分"}


def _open(name, data):
    db = sqlite3.connect(f"file:{data / name}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


def load(data=ROOT / "data"):
    """Every stored game in one shape: {league, id, date, season, final, home, away, hs, as, venue, players, flow}."""
    out = []
    if (data / "history.sqlite").exists():
        db = _open("history.sqlite", data)
        people = collections.defaultdict(list)
        for p in db.execute("SELECT game_id, name, side, pts, reb, ast, tpm, stl, blk FROM player_games"):
            people[p["game_id"]].append(dict(p))
        flow = {r["game_id"]: json.loads(r["json"]) for r in db.execute("SELECT * FROM game_flow WHERE json IS NOT NULL")}
        for g in db.execute("SELECT * FROM games"):
            out.append(dict(league="tpbl", id=str(g["game_id"]), date=g["gamed_at"][:10], season=str(g["season_id"]),
                            final=g["phase"] in FINALS, home=TEAM_SHORT.get(g["home_key"], g["home_key"]),
                            away=TEAM_SHORT.get(g["away_key"], g["away_key"]), hs=g["home_pts"], **{"as": g["away_pts"]},
                            venue=g["venue"], players=people[g["game_id"]], deficit=(flow.get(g["game_id"]) or {}).get("winner_max_deficit")))
    if (data / "plg.sqlite").exists():
        db = _open("plg.sqlite", data)
        people = collections.defaultdict(list)
        for p in db.execute("SELECT game_id, name, side, pts, reb, ast, fg3m tpm, stl, blk FROM player_games"):
            people[p["game_id"]].append(dict(p))
        for g in db.execute("SELECT * FROM games"):
            out.append(dict(league="plg", id=str(g["game_id"]), date=g["date"], season=g["season"], final=g["phase"] in FINALS,
                            home=g["home"], away=g["away"], hs=g["home_pts"], **{"as": g["away_pts"]}, venue=g["venue"],
                            players=people[g["game_id"]], deficit=None))
    if (data / "volley.sqlite").exists():
        db = _open("volley.sqlite", data)
        people = collections.defaultdict(list)
        for p in db.execute("SELECT * FROM player_games"):
            # many old TVL pages list points without a player name: those lines still count when ranking,
            # but are never offered as an idea
            people[(p["league"], p["game_id"])].append(dict(name=p["name"], side=p["side"], pts=p["pts"] or 0))
        for g in db.execute("SELECT * FROM games"):
            out.append(dict(league=g["league"], id=g["game_id"], date=g["date"], season=g["season"], final=g["phase"] in FINALS,
                            home=g["home"], away=g["away"], hs=g["home_sets"], **{"as": g["away_sets"]}, venue=g["venue"],
                            players=people[(g["league"], g["game_id"])], deficit=None))
    return sorted(out, key=lambda g: (g["date"], g["league"], g["id"]))


def _result(g):
    w, l, ws, ls = (g["home"], g["away"], g["hs"], g["as"]) if g["hs"] > g["as"] else (g["away"], g["home"], g["as"], g["hs"])
    return w, l, ws, ls


def _volley(g):
    return g["league"].startswith(("tvl", "tpvl"))


def _idea(kind, g, score, title, text, **facts):
    w, l, ws, ls = _result(g)
    return dict(kind=kind, league=g["league"], date=g["date"], game_id=g["id"], score=score, title=title, text=text,
                facts=dict(winner=w, loser=l, winner_score=ws, loser_score=ls, venue=g["venue"], **facts))


def bests(games):
    """{league: {stat: [(value, date, name, team, opponent, game)] best first}} over all stored games."""
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for g in games:
        for p in g["players"]:
            team, opp = (g["home"], g["away"]) if p["side"] == "home" else (g["away"], g["home"])
            for s in VOLLEY_STATS if _volley(g) else STATS:
                if p.get(s):
                    out[g["league"]][s].append((p[s], g["date"], p["name"], team, opp, g))
    for by in out.values():
        for s in by:
            by[s].sort(key=lambda x: (-x[0], x[1]))
    return out


def records(games):
    """The best single-game mark of every league and stat."""
    ideas = []
    for league, by in bests(games).items():
        for s, rows in by.items():
            v, date, name, team, opp, g = rows[0]
            if any(not r[2] for r in rows if r[0] == v):
                continue                     # the best mark belongs to someone the league's page doesn't name
            unit = STATS[s]
            ideas.append(_idea("record", g, 8, f"{LEAGUES[league]} 單場{STAT_NAME[s]}最高：{name} {v} {unit}",
                               f"{date} {team} 對 {opp}", player=name, team=team, opponent=opp, stat=s, value=v))
    return ideas


def game_ideas(g, best):
    """What makes one past game worth a post (any number of ideas)."""
    ideas, (w, l, ws, ls) = [], _result(g)
    for p in g["players"]:
        if not p["name"]:
            continue
        team, opp = (g["home"], g["away"]) if p["side"] == "home" else (g["away"], g["home"])
        for s in VOLLEY_STATS if _volley(g) else STATS:
            v = p.get(s) or 0
            rows = best[g["league"]].get(s, [])
            if not v or not rows:
                continue
            rank = 1 + sum(1 for r in rows if r[0] > v)
            tied = sum(1 for r in rows if r[0] == v) > 1
            if rank > (TOP_POINTS if s == "pts" else 1) or (tied and s != "pts"):
                continue
            unit = STATS[s]
            mark = f"{LEAGUES[g['league']]} 單場{STAT_NAME[s]}{'最高' if rank == 1 else f'第 {rank} 高'}"
            ideas.append(_idea("performance", g, {1: 10, 2: 8, 3: 7}.get(rank, 5) - (0 if s == "pts" else 1), f"{p['name']} 單場 {v} {unit}",
                               f"{mark}，{team} 對 {opp}", player=p["name"], team=team, opponent=opp, stat=s, value=v, rank=rank,
                               line={k: p.get(k) for k in STATS if p.get(k)}))
        if not _volley(g) and sum(1 for s in ("pts", "reb", "ast", "stl", "blk") if (p.get(s) or 0) >= 10) >= 3:
            ideas.append(_idea("triple_double", g, 6, f"{p['name']}大三元", f"{p['pts']} 分 {p['reb']} 籃板 {p['ast']} 助攻，{team} 對 {opp}",
                               player=p["name"], team=team, opponent=opp, line={k: p.get(k) for k in STATS if p.get(k)}))
    if g["final"]:
        ideas.append(_idea("finals", g, 7, f"總冠軍賽：{w}擊敗{l}", f"{ws} 比 {ls}"))
    if (g.get("deficit") or 0) >= 20:
        ideas.append(_idea("comeback", g, 7, f"{w}落後 {g['deficit']} 分逆轉", f"{ws} 比 {ls} 擊敗{l}", deficit=g["deficit"]))
    if not _volley(g) and ws - ls >= 40:
        ideas.append(_idea("blowout", g, 5, f"{w}大勝{l} {ws - ls} 分", f"{ws} 比 {ls}"))
    if not _volley(g) and ws - ls == 1:
        ideas.append(_idea("one_point", g, 4, f"{w} 1 分險勝{l}", f"{ws} 比 {ls}"))
    if not ideas and g["players"]:           # nothing special: the game's top scorer, as a last resort
        p = max(g["players"], key=lambda x: x.get("pts") or 0)
        top = f"，{p['name']} {p['pts']} 分全場最高" if p["name"] else ""
        ideas.append(_idea("result", g, 2, f"{w}擊敗{l}", f"{ws} 比 {ls}{top}"))
    return ideas


def years_label(then, now):
    n = now.year - int(then[:4])
    return "去年今日" if n == 1 else f"{n} 年前的今天"


def on_this_day(games, day, best=None, top=3):
    """The most notable ideas from games played on this calendar day in earlier years."""
    best = best or bests(games)
    md, out = day.strftime("%m-%d"), []
    for g in games:
        if g["date"][5:] == md and int(g["date"][:4]) < day.year:
            for i in game_ideas(g, best):
                out.append({**i, "post_on": day.isoformat(), "when": years_label(g["date"], day)})
    return sorted(out, key=lambda i: (-i["score"], -(i["facts"].get("value") or 0), i["date"]))[:top]


def versus(games, league, a, b):
    """All stored meetings of two teams, newest first, with the wins of each."""
    met = [g for g in games if g["league"] == league and {g["home"], g["away"]} == {a, b}]
    wins = collections.Counter(_result(g)[0] for g in met)
    return {"kind": "versus", "league": league, "games": len(met), "wins": {a: wins[a], b: wins[b]},
            "last": [(g["date"], *_result(g)) for g in met[::-1][:5]]}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--from", dest="start", help="first day, YYYY-MM-DD (default today)")
    ap.add_argument("--records", action="store_true")
    ap.add_argument("--versus", nargs=3, metavar=("LEAGUE", "A", "B"))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    games = load()
    if a.versus:
        out = [versus(games, *a.versus)]
    elif a.records:
        out = records(games)
    else:
        best = bests(games)
        start = dt.date.fromisoformat(a.start) if a.start else dt.datetime.now(TZ).date()
        out = [i for n in range(a.days) for i in on_this_day(games, start + dt.timedelta(days=n), best, a.top)]
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return
    for i in out:
        if i["kind"] == "versus":
            print(i)
        else:
            print(f"{i.get('post_on', i['date'])}  [{i['score']}] {LEAGUES[i['league']]} {i['date']}  {i['title']}｜{i['text']}")


if __name__ == "__main__":
    main()
