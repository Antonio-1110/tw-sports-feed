"""
TPVL (台灣職業排球聯盟) scraper.  Site: tpvl.tw (Next.js, server-rendered; every value is tagged
data-field="..." data-value="..." in the HTML, so no JS rendering is needed)

  schedule()          -> /matches  (match_no, slug, start_time, teams, sets won, venue, status)
  match(slug)         -> /matches/<slug>: set-by-set scores, team stats, player box score, starting lineups
  standings()         -> /standings
"""
from __future__ import annotations

import re
import time

import requests
from bs4 import BeautifulSoup

BASE = "https://tpvl.tw"
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
                  "Accept-Language": "zh-TW,zh;q=0.9"})
TEAM_ZH = {"taipei-east-power": "伊斯特", "taoyuan-leopards": "雲豹", "hsinchu-collie-engineers": "工程師",
           "taichung-winstreak": "連莊", "tsg-skyhawks": "天鷹"}
PLAYER_FIELDS = ("jersey_number", "position", "points", "sets_played", "fouls",
                 "attack_total", "attack_attempt", "attack_points", "attack_fault",
                 "block_total", "block_attempt", "block_points", "block_fault",
                 "serve_total", "serve_attempt", "serve_points", "serve_fault",
                 "dig_total", "dig_attempt", "dig_excellent", "dig_fault",
                 "reception_total", "reception_attempt", "reception_excellent", "reception_fault",
                 "setting_total", "setting_attempt", "setting_excellent", "setting_fault")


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


def _f(el, field, attr="data-value"):
    x = el.find(attrs={"data-field": field})
    return x.get(attr) if x else None


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def parse_schedule(html):
    soup = BeautifulSoup(html, "html.parser")
    games, seen = [], set()
    for row in soup.select("div.tp-mrow"):
        link = row.find("a", href=re.compile(r"^/matches/"))
        if not link:
            continue
        slug = link["href"].split("/")[-1]
        if slug in seen:
            continue
        seen.add(slug)
        comp = row.find(attrs={"data-taxonomy": "competition"})
        games.append({
            "slug": slug, "match_no": _int(_f(row, "match_no")),
            "league_match_id": _int(_f(row, "league_match_id")),
            "competition": comp.get("data-term") if comp else None,
            "start_time": _f(row, "start_time"),
            "home": _f(row, "home_team"), "away": _f(row, "away_team"),
            "home_sets": _int(_f(row, "home_sets")), "away_sets": _int(_f(row, "away_sets")),
            "venue": _f(row, "venue"), "status": _f(row, "status"),
            "postponed": bool(row.find(attrs={"data-ui": "延賽"})) and "is-on" in str(row.select_one(".ds-pp") or ""),
        })
    return sorted(games, key=lambda g: g["start_time"] or "")


def schedule():
    return parse_schedule(get("/matches"))


def parse_match(html, slug=None):
    soup = BeautifulSoup(html, "html.parser")
    text = re.sub(r"\s+", " ", soup.get_text(" "))
    out = {"league": "tpvl", "slug": slug}
    # set-by-set: "SET 1 主隊 25 - 21 客隊"
    sec = text[text.find("SET BY SET"):text.find("TEAM FORM")]
    out["sets"] = [{"set": int(n), "home": int(h), "away": int(a)}
                   for n, h, a in re.findall(r"SET (\d) \S+ (\d+) - (\d+) \S+", sec)]
    box = soup.select_one("section#box")
    out["players"] = {}
    if box:
        for side in ("home", "away"):
            pane = box.select_one(f".tp-bx-pane.is-{side}")
            rows = []
            for r in (pane.select(".tp-bx-body .tp-bx-r") if pane else []):
                p = r.find(attrs={"data-field": "player"})
                if not p:
                    continue
                d = {"slug": p.get("data-value"), "name": p.get_text(strip=True)}
                for fld in PLAYER_FIELDS:
                    v = _f(r, fld)
                    d[fld] = v if fld == "position" else _int(v)
                rows.append(d)
            out["players"][side] = rows
    hdr = soup.find(attrs={"data-field": "home_team"}), soup.find(attrs={"data-field": "away_team"})
    out["home"], out["away"] = (h.get("data-value") if h else None for h in hdr)
    out["home_name"], out["away_name"] = (h.get_text(strip=True) if h else None for h in hdr)
    # the league's own team colours, set on the match page as CSS variables
    for side in ("home", "away"):
        c = re.search(rf"--{side}_team-primary_color:\s*(#[0-9A-Fa-f]{{6}})", html)
        out[f"{side}_color"] = c.group(1).upper() if c else None
    v = soup.find(attrs={"data-field": "venue"})
    out["venue_name"] = v.get_text(strip=True) if v else None
    att = re.search(r"進場\s*([\d,]+)\s*人", text)
    out["attendance"] = int(att.group(1).replace(",", "")) if att else None
    out["home_sets"] = sum(1 for s in out["sets"] if s["home"] > s["away"])
    out["away_sets"] = sum(1 for s in out["sets"] if s["away"] > s["home"])
    out["is_final"] = max(out["home_sets"], out["away_sets"]) == 3
    if out["players"].get("home"):
        pts = {s: sum(p["points"] or 0 for p in out["players"][s]) for s in ("home", "away")}
        out["checks"] = {"player_points": pts}   # opponents' errors also score, so these are <= set points
    return out


def match(slug):
    return parse_match(get(f"/matches/{slug}"), slug)


if __name__ == "__main__":
    import json, sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "schedule"
    print(json.dumps(schedule() if cmd == "schedule" else match(sys.argv[2]), ensure_ascii=False, indent=1))
