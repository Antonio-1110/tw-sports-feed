"""
Turn a TPVL match (sources/tpvl.py) into the result structure the renderer uses.
Sets play the role of quarters (labels S1..S5); "totals" are sets won so far, so the slide
background follows the team ahead on sets (two-tone when level), like basketball's running score.
"""
from __future__ import annotations

import datetime as dt

TEAMS = {  # slug -> (key, short, English)
    "taipei-east-power": ("eastpower", "伊斯特", "Taipei East Power"),
    "taoyuan-leopards": ("tyleopards", "雲豹", "Taoyuan Leopards"),
    "hsinchu-collie-engineers": ("engineers", "工程師", "Hsinchu Collie Engineers"),
    "taichung-winstreak": ("winstreak", "連莊", "Taichung Winstreak"),
    "tsg-skyhawks": ("skyhawks", "天鷹", "TSG Skyhawks"),
}
WEEKDAY = "一二三四五六日"


def _team(slug, name):
    key, short, en = TEAMS.get(slug, (slug, name or slug, slug))
    return {"id": key, "key": key, "name": name or short, "short": short, "name_en": en, "slug": slug, "logo": None}


def form(schedule, slug, before):
    """W-L and streak from finished matches before `before` (start_time string), this match excluded."""
    w = l = 0
    seq = []
    for m in schedule:
        if m["status"] != "final" or m["start_time"] >= before or slug not in (m["home"], m["away"]):
            continue
        side = "home" if m["home"] == slug else "away"
        won = (m[f"{side}_sets"] or 0) > (m[f"{'away' if side == 'home' else 'home'}_sets"] or 0)
        w, l = w + won, l + (not won)
        seq.append("W" if won else "L")
    streak = 0
    for x in reversed(seq):
        if x != seq[-1]:
            break
        streak += 1
    return {"wins": w, "losses": l, "streak_type": seq[-1] if seq else None, "streak": streak}


def to_result(m, sched_match, schedule=()):
    import datetime as dt
    g = sched_match
    start = dt.datetime.fromisoformat(g["start_time"])
    periods, aw, hw = [], 0, 0
    for s in m["sets"]:
        if s["home"] > s["away"]:
            hw += 1
        else:
            aw += 1
        periods.append({"period": s["set"], "label": f"S{s['set']}", "home_pts": s["home"], "away_pts": s["away"],
                        "home_total": hw, "away_total": aw, "top_scorers": {"home": [], "away": []},
                        "stats": {"home": {}, "away": {}}, "players": {"home": [], "away": []}})
    box = {side: [{"name": p["name"], "number": p["jersey_number"], "position": p["position"], "points": p["points"] or 0,
                   "attack": p["attack_points"] or 0, "block": p["block_points"] or 0, "ace": p["serve_points"] or 0,
                   "attack_attempts": p["attack_total"] or 0, "attack_errors": p["attack_fault"] or 0,
                   "raw": {k: v for k, v in p.items() if k not in ("slug", "name")}}
                  for p in m["players"].get(side, [])] for side in ("home", "away")}
    r = {
        "league": "tpvl", "league_label": "TPVL", "sport": "volleyball",
        "game_id": f"tpvl-{m['slug']}", "date": start.date().isoformat(), "time": start.strftime("%H:%M"),
        "weekday": f"({WEEKDAY[start.weekday()]})", "venue": m.get("venue_name") or g.get("venue"),
        "status": "COMPLETED", "home": dict(_team(m["home"], m.get("home_name")), color=m.get("home_color")),
        "away": dict(_team(m["away"], m.get("away_name")), color=m.get("away_color")),
        "home_score": hw, "away_score": aw, "attendance": m.get("attendance"),
        "periods": periods, "box": box, "storylines": [],
        "checks": {"sets_match_schedule": (hw, aw) == (g.get("home_sets"), g.get("away_sets")), "has_box": bool(box["home"] and box["away"])},
    }
    r["is_final"] = bool(m.get("is_final")) and all(r["checks"].values())
    r["form"], r["form_before"] = {}, {}
    for side in ("home", "away"):
        f = form(schedule, m[side], g["start_time"])
        r["form_before"][side] = dict(f)
        won = r[f"{side}_score"] > r[f"{'away' if side == 'home' else 'home'}_score"]
        t = "W" if won else "L"
        f["wins"] += won
        f["losses"] += not won
        f["streak"] = f["streak"] + 1 if f["streak_type"] == t else 1
        f["streak_type"] = t
        r["form"][side] = f
    return r


# Fallback venue names for the schedule's venue slugs, used only when the match page gives none.
VENUES = {
    "fengshan": "鳳山體育館", "hsinchu-stadium": "新竹市立體育館", "ntu-sports-center": "臺大綜合體育館",
    "ntus": "臺體大體育館", "chungyuan": "中原大學體育館", "ncku-chungcheng": "成大中正堂",
}
IN_PROGRESS = dt.timedelta(hours=3)   # a match this fresh may not be final yet


def preview_items(schedule, now, days=2, venue_name=None):
    """Upcoming TPVL matches within `days`, in the same shape as tpbl_scraper.preview_items (for the
    stories): both teams' record, streak, last-5 form and this season's earlier meetings.
    game_id is "tpvl-<slug>", the same key the schedule cache and published_stories use.
    venue_name: optional slug -> name lookup (the match page), called only within 24 h of the start;
    VENUES is the fallback."""
    start = lambda m: dt.datetime.fromisoformat(m["start_time"])  # noqa: E731
    final = [m for m in schedule if m["status"] == "final" and start(m) + IN_PROGRESS <= now]
    final_slugs = {m["slug"] for m in final}
    end = now.date() + dt.timedelta(days=days)
    out = []
    for m in schedule:
        if m["slug"] in final_slugs or m.get("postponed") or not m.get("home") or not m.get("away"):
            continue
        s = start(m)
        if not (now.date() - dt.timedelta(days=1) <= s.date() <= end):
            continue
        venue = ""
        if venue_name and now >= s - dt.timedelta(hours=24):   # look up only matches whose story is near
            try:
                venue = venue_name(m["slug"]) or ""
            except Exception:  # noqa: BLE001
                venue = ""
        venue = venue or VENUES.get(m.get("venue") or "", "")
        item = {"game_id": f"tpvl-{m['slug']}", "league": "tpvl", "date": s.date().isoformat(),
                "time": s.strftime("%H:%M"), "weekday": f"({WEEKDAY[s.weekday()]})", "venue": venue,
                "home": _team(m["home"], None), "away": _team(m["away"], None), "form": {}, "h2h": []}
        for side in ("home", "away"):
            slug = m[side]
            f = form(final, slug, "9999-12-31")
            seq = []
            for x in final:
                if slug in (x["home"], x["away"]):
                    me = "home" if x["home"] == slug else "away"
                    op = "away" if me == "home" else "home"
                    seq.append("W" if (x[f"{me}_sets"] or 0) > (x[f"{op}_sets"] or 0) else "L")
            f["last5"] = "".join(seq[-5:])
            item["form"][side] = f
        for x in final:
            if {x["home"], x["away"]} == {m["home"], m["away"]}:
                ws, ls = ("home", "away") if (x["home_sets"] or 0) > (x["away_sets"] or 0) else ("away", "home")
                item["h2h"].append({"date": x["start_time"][:10], "winner": _team(x[ws], None)["key"],
                                    "winner_pts": x[f"{ws}_sets"], "loser": _team(x[ls], None)["key"],
                                    "loser_pts": x[f"{ls}_sets"]})
        out.append(item)
    return out
