"""
Turn a TVL 企業排球聯賽 match (sources/tvl.py) into the volleyball result structure (same as TPVL),
so it gets the same set-by-set carousel. Team colours come from the jersey colours the league lists
for each match; if both are too alike, the away side switches to silver so the slides stay readable.
"""
from __future__ import annotations

import datetime as dt

TEAMS = {  # name -> (ascii key, short name)
    "三福產業": ("sunford", "三福"), "屏東台電": ("ptpower", "台電"), "新竹可利工程師": ("collie", "可利"),
    "桃園龍邁建設": ("longmai", "龍邁"), "臺北鳳凰": ("phoenix", "鳳凰"), "雲林美津濃": ("mizuno", "美津濃"),
    "新北中纖": ("cfc", "中纖"), "義力營造": ("yili", "義力"), "臺北鯨華": ("jinghua", "鯨華"), "高雄台電": ("khpower", "台電"),
}
WEEKDAY = "一二三四五六日"


def _rgb(h):
    h = (h or "#888888").lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _dist(a, b):
    return sum((x - y) ** 2 for x, y in zip(_rgb(a), _rgb(b))) ** 0.5


def _team(name, colour):
    key, short = TEAMS.get(name, (f"tvl{abs(hash(name)) % 1000}", name))
    return {"id": key, "key": key, "name": name, "short": short, "color": colour, "logo": None}


def colours(g):
    """(home, away) colours for a scheduled match: its jersey colours, the away side silver if both are too alike."""
    hc, ac = g.get("home_color") or "#1f4e8c", g.get("away_color") or "#c9ced3"
    return hc, "#9aa3ad" if _dist(hc, ac) < 90 else ac


def form(schedule, name, before):
    w = l = 0
    seq = []
    for g in schedule:
        if g["status"] != "final" or (g["date"], g["time"] or "") >= before or name not in (g["home"], g["away"]):
            continue
        side = "home" if g["home"] == name else "away"
        won = g[f"{side}_sets"] > g[f"{'away' if side == 'home' else 'home'}_sets"]
        w, l = w + won, l + (not won)
        seq.append("W" if won else "L")
    streak = 0
    for x in reversed(seq):
        if x != seq[-1]:
            break
        streak += 1
    return {"wins": w, "losses": l, "streak_type": seq[-1] if seq else None, "streak": streak}


def to_result(m, g, schedule=()):
    d = dt.date.fromisoformat(g["date"])
    hc, ac = colours(g)
    periods, aw, hw = [], 0, 0
    for s in m["sets"]:
        hw += s["home"] > s["away"]
        aw += s["away"] > s["home"]
        periods.append({"period": s["set"], "label": f"S{s['set']}", "home_pts": s["home"], "away_pts": s["away"],
                        "home_total": hw, "away_total": aw, "top_scorers": {"home": [], "away": []},
                        "stats": {"home": {}, "away": {}}, "players": {"home": [], "away": []}})
    gender = g["gender"]
    label = "企業聯賽 男子組" if gender == "men" else "企業聯賽 女子組"
    r = {
        "league": f"tvl-{gender}", "league_label": label, "sport": "volleyball",
        "hashtags": ["企業排球聯賽", "台灣排球"],
        "game_id": f"tvl-{gender}-{g['id']}", "date": g["date"], "time": g["time"], "weekday": f"({WEEKDAY[d.weekday()]})",
        "venue": m.get("venue_name") or g.get("venue"), "status": "COMPLETED",
        "home": _team(g["home"], hc), "away": _team(g["away"], ac),
        "home_score": hw, "away_score": aw, "attendance": None,
        "periods": periods, "box": {s: m["players"].get(s, []) for s in ("home", "away")}, "storylines": [],
        "checks": {"sets_match_schedule": (hw, aw) == (g["home_sets"], g["away_sets"]),
                   "names_match": (m.get("home_name"), m.get("away_name")) == (g["home"], g["away"]),
                   "has_box": bool(m["players"].get("home") and m["players"].get("away"))},
    }
    if not r["checks"]["has_box"]:
        # the league sometimes never enters player stats (seen on women's games): post without them after 14 h
        start = dt.datetime.fromisoformat(f"{g['date']}T{g['time'] or '12:00'}")
        if dt.datetime.now() - start > dt.timedelta(hours=14):
            r["checks"]["has_box"] = True
            r["no_box"] = True
    r["is_final"] = bool(m.get("is_final")) and all(r["checks"].values())
    r["form"], r["form_before"] = {}, {}
    for side in ("home", "away"):
        f = form(schedule, g[side], (g["date"], g["time"] or ""))
        r["form_before"][side] = dict(f)
        won = r[f"{side}_score"] > r[f"{'away' if side == 'home' else 'home'}_score"]
        t = "W" if won else "L"
        f["wins"] += won
        f["losses"] += not won
        f["streak"] = f["streak"] + 1 if f["streak_type"] == t else 1
        f["streak_type"] = t
        r["form"][side] = f
    return r
