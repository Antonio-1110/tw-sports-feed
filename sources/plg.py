"""
P. LEAGUE+ (PLG) scraper.  Site: pleagueofficial.com (server-rendered HTML + two JSON/HTML APIs)

  schedule()          -> list of games from the regular-season, play-in, playoffs and finals pages
                         (id, phase, date, time, teams, scores, venue, attendance). Raises if the site is down.
  box(game_id, tab)   -> /api/boxscore.preciser.php  tab = total | q1 | q2 | q3 | q4 | ot1 | ot2
  result(game_id)     -> normalized result: quarter scores, team totals, players (total + per quarter)
  pbp_uuid(game_id)   -> uuid for /api/playbyplay.php (returns an HTML table)
"""
from __future__ import annotations

import datetime as dt
import re
import time

import requests
from bs4 import BeautifulSoup

BASE = "https://pleagueofficial.com"
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
                  "Accept-Language": "zh-TW,zh;q=0.9"})
PAGES = {"regular": "/schedule-regular-season", "playin": "/schedule-play-in", "playoffs": "/schedule-playoffs", "finals": "/schedule-finals"}
TEAM_KEY = {"勇士": "braves", "領航猿": "pilots", "獵鷹": "ghosthawks", "洋基工程": "yankey", "鋼鐵人": "steelers", "攻城獅": "lioneers"}


def get(path, **kw):
    for i in range(3):
        try:
            r = S.get(BASE + path, timeout=30, **kw)
            r.raise_for_status()
            return r
        except requests.RequestException:
            if i == 2:
                raise
            time.sleep(2 * (i + 1))


def _season_start():
    """PLG seasons run from autumn into June of the next year."""
    today = dt.date.today()
    return today.year if today.month >= 7 else today.year - 1


def _season_year(month, start=None):
    """The page shows MM/DD only."""
    start = _season_start() if start is None else start
    return start if month >= 7 else start + 1


def parse_schedule(html, phase="regular", season_start=None):
    soup = BeautifulSoup(html, "html.parser")
    games = []
    for row in soup.select("div.match_row"):
        link = row.find("a", href=re.compile(r"^/game/\d+"))
        if not link:
            continue
        gid = int(link["href"].split("/")[-1])
        try:
            dt_box = row.select_one(".match_row_datetime")
            md = dt_box.find("h5").get_text(strip=True)
            tm = dt_box.find("h6").get_text(strip=True)
            m, d = map(int, md.split("/"))
            if phase != "regular":
                dt.time.fromisoformat(tm)
        except (AttributeError, ValueError):
            if phase == "regular":
                raise
            continue          # a playoff slot with no date or time yet
        names = [s.get_text(strip=True) for s in row.select("span.PC_only.fs14")]
        en = [s.get_text(strip=True) for s in row.select("span.fs12.PC_only")]
        scores = [h.get_text(strip=True) for h in row.select("h6.PC_only.ff8bit")]
        info = row.select("div.col-lg-4 h5")
        seat = row.select_one("div.PC_only img[src*='seat']")
        att = seat.parent.get_text(" ", strip=True) if seat else ""
        a = re.match(r"([\d,]+)\s*/\s*([\d,]+)", att)
        sc = [int(x) if x.isdigit() else None for x in scores] + [None, None]
        games.append({
            "id": gid, "phase": phase,
            "date": dt.date(_season_year(m, season_start), m, d).isoformat(), "time": tm,
            "code": info[0].get_text(strip=True) if info else None,
            "venue": info[1].get_text(strip=True) if len(info) > 1 else None,
            "away": names[0] if names else None, "home": names[1] if len(names) > 1 else None,
            "away_en": en[0] if en else None, "home_en": en[1] if len(en) > 1 else None,
            "away_score": sc[0], "home_score": sc[1],
            "attendance": int(a.group(1).replace(",", "")) if a else None,
            "capacity": int(a.group(2).replace(",", "")) if a else None,
            "status": "COMPLETED" if sc[0] is not None and sc[1] is not None and (sc[0] or sc[1]) else "SCHEDULED",
        })
    return games


def schedule(phases=tuple(PAGES)):
    """Network and server errors are raised: a site that is down must not look like "no games".
    A playoff page that is missing (404) or lists nothing is normal outside the playoffs."""
    out = []
    start = _season_start()
    for ph in phases:
        # playoff pages are asked for by season, so last season's games can't be taken for this one's
        path = PAGES[ph] if ph == "regular" else f"{PAGES[ph]}/{start}-{(start + 1) % 100:02d}"
        try:
            html = get(path).text
        except requests.HTTPError as e:
            if ph != "regular" and e.response is not None and e.response.status_code == 404:
                continue
            raise
        out += parse_schedule(html, ph, None if ph == "regular" else start)
    return sorted(out, key=lambda g: (g["date"], g["time"]))


def box(game_id, tab="total"):
    r = get(f"/api/boxscore.preciser.php?id={game_id}&away_tab={tab}&home_tab={tab}")
    return r.json()["data"]


def _player(p):
    n = lambda k: int(p.get(k) or 0) if str(p.get(k) or "0").lstrip("-").isdigit() else 0  # noqa: E731
    return {"id": p.get("player_id"), "person_id": p.get("personId"), "name": p.get("name_alt") or p.get("name"),
            "number": p.get("jersey"), "starter": bool(p.get("starter")), "mins": p.get("mins"),
            "pts": n("points"), "reb": n("reb"), "oreb": n("reb_o"), "dreb": n("reb_d"), "ast": n("ast"),
            "stl": n("stl"), "blk": n("blk"), "tov": n("turnover"), "pf": n("pfoul"),
            "fg2": [n("two_m"), n("two")], "fg3": [n("trey_m"), n("trey")], "ft": [n("ft_m"), n("ft")],
            "eff": n("eff"), "plus_minus": n("positive")}


def result(game_id, with_quarters=True):
    tot = box(game_id, "total")
    periods = []
    for q in ("q1", "q2", "q3", "q4", "ot1", "ot2"):
        h, a = tot.get(f"{q}_home"), tot.get(f"{q}_away")
        if h in (None, "-") or a in (None, "-"):
            continue
        per = {"label": q.upper().replace("OT1", "OT"), "home_pts": int(h), "away_pts": int(a)}
        if with_quarters:
            b = box(game_id, q)
            per["players"] = {s: [_player(p) for p in b.get(s, [])] for s in ("home", "away")}
            time.sleep(0.3)
        periods.append(per)
    run = {"home": 0, "away": 0}
    for p in periods:
        for s in run:
            run[s] += p[f"{s}_pts"]
            p[f"{s}_total"] = run[s]
    players = {s: [_player(p) for p in tot.get(s, [])] for s in ("home", "away")}
    checks = {"periods_sum": run["home"] == tot["score_home"] and run["away"] == tot["score_away"],
              "box_sum": all(sum(p["pts"] for p in players[s]) == tot[f"score_{s}"] for s in ("home", "away"))}
    return {"league": "plg", "game_id": game_id, "status": tot.get("match_status"),
            "home_score": tot["score_home"], "away_score": tot["score_away"], "periods": periods,
            "players": players, "team_totals": {"home": tot.get("home_total"), "away": tot.get("away_total")},
            "checks": checks, "is_final": tot.get("match_status") == "complete" and all(checks.values())}


def pbp_uuid(game_id):
    m = re.search(r"getPlayByPlay\('([0-9a-f-]{36})'\)", get(f"/game/{game_id}").text)
    return m.group(1) if m else None


def pbp(game_id):
    """Rows of the play-by-play table: quarter, clock, team side, text, score."""
    uuid = pbp_uuid(game_id)
    if not uuid:
        return []
    html = get(f"/api/playbyplay.php?uuid={uuid}").json().get("data") or ""
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for tr in soup.find_all("tr"):
        cls = " ".join(tr.get("class", []))
        q = re.search(r"(Q\d|OT\d)-tr", cls)
        cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if q and cells:
            rows.append({"quarter": q.group(1), "cells": cells})
    return rows


if __name__ == "__main__":
    import json, sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "schedule"
    if cmd == "schedule":
        print(json.dumps(schedule(), ensure_ascii=False, indent=1))
    elif cmd == "game":
        print(json.dumps(result(int(sys.argv[2])), ensure_ascii=False, indent=1))
