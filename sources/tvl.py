"""
TVL 企業排球聯賽 scraper. Site: tvl.ctvba.org.tw (server-rendered, same platform family as PLG).

  schedule(gender)  -> "all" (/schedule-mix, default), "men" (/schedule) or "women" (/wschedule): games with id, date, time,
                       home/away names, jersey colours, sets won, venue, game number
  match(game_id, gender) -> /game/<id> (men) or /wgame/<id> (women): set-by-set scores, status, players' attack/block/serve points
Home = 深色隊 (listed first), away = 淺色隊.
"""
from __future__ import annotations

import datetime as dt
import re
import time

import requests
from bs4 import BeautifulSoup

BASE = "https://tvl.ctvba.org.tw"
PAGES = {"men": "/schedule", "women": "/wschedule", "all": "/schedule-mix"}
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
                  "Accept-Language": "zh-TW,zh;q=0.9"})


def get(path):
    for i in range(3):
        try:
            r = S.get(BASE + path, timeout=30)
            r.raise_for_status()
            return r.text
        except requests.RequestException:
            if i == 2:
                raise
            time.sleep(2 * (i + 1))


def _season_year(month, today=None):
    today = today or dt.date.today()
    start = today.year if today.month >= 7 else today.year - 1   # season runs Oct -> spring
    return start if month >= 7 else start + 1


def _int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def parse_schedule(html, gender="men"):
    soup = BeautifulSoup(html, "html.parser")
    games = []
    for row in soup.select("div.match_row"):
        link = row.find("a", href=re.compile(r"^/w?game/\d+$"))
        if not link:
            continue
        gid = int(link["href"].split("/")[-1])
        dtb = row.select_one(".match_row_datetime")
        h5 = [x.get_text(strip=True) for x in dtb.find_all("h5")] if dtb else []
        tm = dtb.find("h6").get_text(strip=True) if dtb and dtb.find("h6") else None
        md = next((x for x in h5 if re.fullmatch(r"\d{1,2}/\d{1,2}", x)), None)
        if not md:
            continue
        m, d = map(int, md.split("/"))
        names = [s.get_text(strip=True) for s in row.select("span.PC_only.fs14")]
        colours = [s.get("style", "").split("color:")[-1].strip(" ;") for s in row.select("h6.fs12 span[style*=color]")]
        scores = [_int(x.get_text(strip=True)) for x in row.select("h6.PC_only.fs26")]
        info = [x.get_text(strip=True) for x in row.select("div.col-6.text-center h5")]
        game_no = next((x for x in info if x.startswith("Game")), None)
        venue = next((x for x in info if x and not x.startswith("Game") and not re.match(r"\d", x)), None)
        hs, as_ = (scores + [None, None])[:2]
        g_gender = ("women" if link["href"].startswith("/wgame") else "men") if gender == "all" else gender
        games.append({
            "id": gid, "gender": g_gender, "path": link["href"], "game_no": game_no,
            "date": dt.date(_season_year(m), m, d).isoformat(), "time": tm, "venue": venue,
            "home": names[0] if names else None, "away": names[1] if len(names) > 1 else None,
            "home_color": colours[0] if colours else None, "away_color": colours[1] if len(colours) > 1 else None,
            "home_sets": hs, "away_sets": as_,
            "status": "final" if max(hs or 0, as_ or 0) == 3 else "scheduled",
        })
    return sorted(games, key=lambda g: (g["date"], g["time"] or "", g["id"]))


def schedule(gender="all"):
    """gender "all" reads /schedule-mix (men + women in one request; gender taken from /game vs /wgame links)."""
    return parse_schedule(get(PAGES[gender]), gender)


def _scoring_table(soup, box_id):
    t = soup.select_one(f"#{box_id} table")
    out = []
    if not t:
        return out
    for tr in t.find_all("tr")[1:]:
        c = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
        if len(c) < 7 or not c[0].isdigit():
            continue
        out.append({"number": int(c[0]), "name": c[1], "position": c[2], "attack": _int(c[3]) or 0,
                    "block": _int(c[4]) or 0, "ace": _int(c[5]) or 0, "points": _int(c[6]) or 0})
    return out


def parse_match(html, game_id):
    soup = BeautifulSoup(html, "html.parser")
    text = re.sub(r"\s+", " ", soup.get_text(" "))
    out = {"league": "tvl", "game_id": game_id, "status": "final" if "已完賽" in text else "scheduled"}
    t = soup.find("table")
    rows = [[td.get_text(strip=True) for td in tr.find_all(["td", "th"])] for tr in t.find_all("tr")] if t else []
    teams = [r for r in rows if r and r[0] not in ("TEAM", "")][:2]
    sets = []
    if len(teams) == 2:
        for k in range(1, 6):
            h, a = _int(teams[0][k]) if k < len(teams[0]) else None, _int(teams[1][k]) if k < len(teams[1]) else None
            if h is not None and a is not None:
                sets.append({"set": k, "home": h, "away": a})
        out["home_name"], out["away_name"] = teams[0][0], teams[1][0]
    out["sets"] = sets
    out["home_sets"] = sum(s["home"] > s["away"] for s in sets)
    out["away_sets"] = sum(s["away"] > s["home"] for s in sets)
    out["players"] = {"home": _scoring_table(soup, "boxscore_2"), "away": _scoring_table(soup, "boxscore_12")}
    mm = re.search(r"(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}):\d{2} (\S+)", text)
    if mm:
        out["date"], out["time"], out["venue_name"] = mm.group(1), mm.group(2), mm.group(3)
    out["is_final"] = out["status"] == "final" and max(out["home_sets"], out["away_sets"]) == 3
    return out


def match(game_id, gender="men"):
    return parse_match(get(f"/{'wgame' if gender == 'women' else 'game'}/{game_id}"), game_id)
