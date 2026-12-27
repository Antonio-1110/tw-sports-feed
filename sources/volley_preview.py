"""
Upcoming volleyball games (TPVL and TVL 企業排球聯賽) in the same shape as tpbl_scraper.preview_items, for
the stories. "Points" in the earlier meetings are sets. game_id is the key the schedule cache and
published_stories use ("tpvl-<slug>", "tvl-<gender>-<id>").

  tpvl_items(schedule, now, days)   schedule: tpvl.schedule()
  tvl_items(schedule, now, days)    schedule: tvl.schedule("all"), men and women
"""
from __future__ import annotations

import datetime as dt

import tpvl_adapter
import tvl_adapter

WEEKDAY = "一二三四五六日"
TPVL_VENUES = {   # the schedule page only has the site's short codes; names as on its match pages
    "chungyuan": "中原大學體育館", "fengshan": "高雄市鳳山體育館", "hsinchu-stadium": "新竹市立體育館",
    "ncku-chungcheng": "國立成功大學中正堂", "ntu-sports-center": "國立臺灣大學綜合體育館",
    "ntus": "國立臺灣體育運動大學體育館",
}


def _won(g, team):
    side, other = ("home", "away") if g["home"] == team else ("away", "home")
    return g[f"{side}_sets"] > g[f"{other}_sets"]


def _form(final, team):
    seq = ["W" if _won(g, team) else "L" for g in final if team in (g["home"], g["away"])]
    streak = 0
    for x in reversed(seq):
        if x != seq[-1]:
            break
        streak += 1
    return {"wins": seq.count("W"), "losses": seq.count("L"), "streak_type": seq[-1] if seq else None,
            "streak": streak, "last5": "".join(seq[-5:])}


def _items(games, known, now, days, describe):
    """games: one competition's season, each with date, time, home, away, home_sets, away_sets, status."""
    games = sorted((g for g in games if g["date"] and g["time"]), key=lambda g: (g["date"], g["time"]))
    final = [g for g in games if g["status"] == "final"]
    first, last = now.date() - dt.timedelta(days=1), now.date() + dt.timedelta(days=days)
    out = []
    for g in games:
        d = dt.date.fromisoformat(g["date"])
        if g["status"] == "final" or g.get("postponed") or not first <= d <= last:
            continue
        if g["home"] not in known or g["away"] not in known:
            print("story skipped, teams not known yet:", g["date"], g["time"], g["away"], "vs", g["home"])   # "W.112"
            continue
        item = {"date": g["date"], "time": g["time"], "weekday": f"({WEEKDAY[d.weekday()]})", **describe(g)}
        item["form"] = {side: _form(final, g[side]) for side in ("home", "away")}
        item["h2h"] = []
        for x in final:
            if {x["home"], x["away"]} == {g["home"], g["away"]}:
                win, lose = ("home", "away") if _won(x, x["home"]) else ("away", "home")
                item["h2h"].append({"date": x["date"], "winner": known[x[win]][0], "winner_pts": x[f"{win}_sets"],
                                    "loser": known[x[lose]][0], "loser_pts": x[f"{lose}_sets"]})
        out.append(item)
    return out


def tpvl_items(schedule, now, days=2):
    games = []
    for m in schedule:
        date, _, time = (m["start_time"] or "").partition("T")
        games.append({**m, "date": date, "time": time[:5]})

    def describe(m):
        return {"game_id": f"tpvl-{m['slug']}", "league": "tpvl", "venue": TPVL_VENUES.get(m["venue"], ""),
                "phase": m.get("competition"),
                "home": tpvl_adapter._team(m["home"], None), "away": tpvl_adapter._team(m["away"], None)}
    return _items(games, tpvl_adapter.TEAMS, now, days, describe)


def tvl_items(schedule, now, days=2):
    def describe(g):
        home, away = tvl_adapter.colours(g)
        return {"game_id": f"tvl-{g['gender']}-{g['id']}", "league": f"tvl-{g['gender']}",
                "venue": (g["venue"] or "").split("|")[0],
                "neutral": True,       # teams travel together from city to city: nobody is at home
                "home": tvl_adapter._team(g["home"], home), "away": tvl_adapter._team(g["away"], away)}
    return [item for gender in ("men", "women")
            for item in _items([g for g in schedule if g["gender"] == gender], tvl_adapter.TEAMS, now, days, describe)]
