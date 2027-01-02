"""
Turn a PLG result (sources/plg.py) into the normalized result the renderer and narrative use
(same shape as tpbl_scraper.normalize_result), so PLG games get the same carousels.

PLG gives player lines per quarter, so per-quarter team stats are summed from them. It has no
paint / fast-break / second-chance splits, so those insights simply don't fire.
"""
from __future__ import annotations

import datetime as dt

TEAMS = {  # schedule short name -> (key, full name, English)
    "勇士": ("braves", "臺北富邦勇士", "Taipei Fubon Braves"),
    "領航猿": ("pilots", "桃園璞園領航猿", "Taoyuan Pauian Pilots"),
    "獵鷹": ("ghosthawks", "台鋼獵鷹", "TSG GhostHawks"),
    "方舟": ("ark", "洋基工程方舟", "Yankey Ark"),
}
WEEKDAY = "一二三四五六日"


def _team(short):
    key, name, en = TEAMS.get(short, (short, short, short))
    return {"id": key, "name": name, "key": key, "name_en": en, "logo": None}


def _frac(m, a):
    return f"{m}/{a}"


def _sum_stats(players):
    fgm = sum(p["fg2"][0] + p["fg3"][0] for p in players)
    fga = sum(p["fg2"][1] + p["fg3"][1] for p in players)
    tm = sum(p["fg3"][0] for p in players)
    ta = sum(p["fg3"][1] for p in players)
    ftm = sum(p["ft"][0] for p in players)
    fta = sum(p["ft"][1] for p in players)
    return {"field_goals": _frac(fgm, fga), "field_goals_percentage": f"{100 * fgm / fga:.1f}" if fga else "0",
            "three_pointers": _frac(tm, ta), "three_pointers_percentage": f"{100 * tm / ta:.1f}" if ta else "0",
            "free_throws": _frac(ftm, fta), "rebounds": sum(p["reb"] for p in players),
            "assists": sum(p["ast"] for p in players), "steals": sum(p["stl"] for p in players),
            "blocks": sum(p["blk"] for p in players), "turnovers": sum(p["tov"] for p in players),
            "offensive_rebounds": sum(p["oreb"] for p in players)}


def _line(p):
    fgm, fga = p["fg2"][0] + p["fg3"][0], p["fg2"][1] + p["fg3"][1]
    return {"name": p["name"], "number": p["number"], "pts": p["pts"], "reb": p["reb"], "ast": p["ast"],
            "stl": p["stl"], "blk": p["blk"], "fg": _frac(fgm, fga), "three": _frac(*p["fg3"])}


def _minutes(m):
    try:
        mm, ss = str(m).split(":")
        return round(int(mm) + int(ss) / 60, 1)
    except ValueError:
        return 0.0


def _regular(g):
    return g.get("phase", "regular") == "regular"


def form(schedule, team_short, before_date, before_id):
    """W-L and current streak from finished regular-season games before this one."""
    w = l = 0
    seq = []
    for g in schedule:
        if not _regular(g) or g["status"] != "COMPLETED" or (g["date"], g["id"]) >= (before_date, before_id):
            continue
        if team_short not in (g["home"], g["away"]):
            continue
        side = "home" if g["home"] == team_short else "away"
        won = g[f"{side}_score"] > g[f"{'away' if side == 'home' else 'home'}_score"]
        w, l = w + won, l + (not won)
        seq.append("W" if won else "L")
    streak = 0
    for x in reversed(seq):
        if x != seq[-1]:
            break
        streak += 1
    return {"wins": w, "losses": l, "streak_type": seq[-1] if seq else None, "streak": streak}


def to_result(res, sched_game, schedule=()):
    g = sched_game
    d = dt.date.fromisoformat(g["date"])
    periods = []
    for i, p in enumerate(res["periods"]):
        pl = p.get("players") or {"home": [], "away": []}
        played = {s: [x for x in pl[s] if x["mins"] not in (None, "", "DNP", "0:00")] for s in ("home", "away")}
        periods.append({
            "period": i + 1, "label": p["label"],
            "home_pts": p["home_pts"], "away_pts": p["away_pts"],
            "home_total": p["home_total"], "away_total": p["away_total"],
            "top_scorers": {s: [{"name": x["name"], "number": x["number"], "pts": x["pts"]}
                                for x in sorted(played[s], key=lambda x: -x["pts"])[:2] if x["pts"] > 0]
                            for s in ("home", "away")},
            "stats": {s: _sum_stats(played[s]) for s in ("home", "away")},
            "players": {s: [_line(x) for x in played[s]] for s in ("home", "away")},
        })
    box = {s: [{"name": x["name"], "number": x["number"], "starter": x["starter"], "minutes": _minutes(x["mins"]),
                "pts": x["pts"], "reb": x["reb"], "ast": x["ast"], "stl": x["stl"], "blk": x["blk"], "tov": x["tov"],
                "fg": _frac(x["fg2"][0] + x["fg3"][0], x["fg2"][1] + x["fg3"][1]), "three": _frac(*x["fg3"]),
                "ft": _frac(*x["ft"]), "plus_minus": x["plus_minus"], "pir": x["eff"]}
               for x in res["players"][s] if x["mins"] not in (None, "", "DNP")] for s in ("home", "away")}
    leaders = {s: {k: sorted(box[s], key=lambda x: -x[k])[:1] for k in ("pts", "reb", "ast")} for s in ("home", "away")}
    r = {
        "league": "plg", "league_label": "PLG",
        "game_id": res["game_id"], "date": g["date"], "time": g["time"], "weekday": f"({WEEKDAY[d.weekday()]})",
        "venue": g.get("venue"), "status": "COMPLETED", "is_live": False,
        "home": _team(g["home"]), "away": _team(g["away"]),
        "home_score": res["home_score"], "away_score": res["away_score"],
        "attendance": g.get("attendance") or None,
        "form": {s: form(list(schedule), g[s], g["date"], g["id"]) for s in ("home", "away")},
        "periods": periods,
        "team_stats": {s: _sum_stats([x for x in res["players"][s] if x["mins"] not in (None, "", "DNP")])
                       for s in ("home", "away")},
        "box": box, "leaders": leaders, "storylines": [],
        "checks": res["checks"], "is_final": res["is_final"],
    }
    if not _regular(g):
        r["form"] = {}   # records and streaks are regular-season only, so a playoff post states neither
    # form above is BEFORE the game; the narrative expects it to include this game (like TPBL's)
    for s in r["form"]:
        f = r["form"][s]
        won = r[f"{s}_score"] > r[f"{'away' if s == 'home' else 'home'}_score"]
        t = "W" if won else "L"
        f["wins"] += won
        f["losses"] += not won
        f["streak"] = f["streak"] + 1 if f["streak_type"] == t else 1
        f["streak_type"] = t
    return r


IN_PROGRESS = dt.timedelta(hours=3)   # the schedule page shows live scores, so a game this fresh may not be final


def _start(g):
    return dt.datetime.fromisoformat(f"{g['date']}T{g['time']}")


def preview_items(schedule, now, days=2):
    """Upcoming PLG games within `days`, in the same shape as tpbl_scraper.preview_items (for the
    stories): both teams' record, streak, last-5 form and this season's earlier meetings.
    game_id is "plg-<id>", the same key the schedule cache and published_stories use."""
    final = [g for g in schedule if g["status"] == "COMPLETED" and _start(g) + IN_PROGRESS <= now]
    final_ids = {g["id"] for g in final}
    end = now.date() + dt.timedelta(days=days)
    out = []
    for g in schedule:
        if g["id"] in final_ids or not (now.date() - dt.timedelta(days=1) <= dt.date.fromisoformat(g["date"]) <= end):
            continue
        if not g.get("time") or not g.get("home") or not g.get("away"):
            continue
        if not _regular(g) and not (g["home"] in TEAMS and g["away"] in TEAMS):
            continue          # the opponent isn't decided yet
        d = dt.date.fromisoformat(g["date"])
        item = {"game_id": f"plg-{g['id']}", "league": "plg", "phase": g.get("phase", "regular"), "date": g["date"], "time": g["time"],
                "weekday": f"({WEEKDAY[d.weekday()]})", "venue": g.get("venue") or "",
                "home": _team(g["home"]), "away": _team(g["away"]), "form": {}, "h2h": []}
        for side in ("home", "away"):
            short = g[side]
            f = form(final, short, "9999-12-31", 10 ** 9)
            seq = []
            for x in filter(_regular, final):
                if short in (x["home"], x["away"]):
                    s = "home" if x["home"] == short else "away"
                    o = "away" if s == "home" else "home"
                    seq.append("W" if x[f"{s}_score"] > x[f"{o}_score"] else "L")
            f["last5"] = "".join(seq[-5:])
            if not _regular(g):
                f["streak_type"], f["streak"] = None, 0   # a regular-season streak may be broken by now
            item["form"][side] = f
        for x in final:
            if {x["home"], x["away"]} == {g["home"], g["away"]}:
                ws, ls = ("home", "away") if x["home_score"] > x["away_score"] else ("away", "home")
                item["h2h"].append({"date": x["date"], "winner": _team(x[ws])["key"], "winner_pts": x[f"{ws}_score"],
                                    "loser": _team(x[ls])["key"], "loser_pts": x[f"{ls}_score"]})
        out.append(item)
    return out
