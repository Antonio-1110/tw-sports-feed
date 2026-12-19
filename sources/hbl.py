"""
HBL (高中籃球聯賽) collector.  Site: hbl.com.tw (Xceed Sports platform; tables are drawn in the browser)

The player box scores only appear after the page's own script runs, so the pages are opened in headless
Chromium (Playwright, already installed for the renderers) set to Taiwan time, and the parsers below read
the drawn tables. Every parser is a plain function over HTML, so the tests run without a browser.

  standings(html)            -> groups with rank, team, W-L, streak (schedule page)
  games(html)                -> game cards on the schedule page: id, start, game no., venue, status, quarters
  date_tabs(html)            -> the schedule's date buttons, e.g. ("12/19（週六）", 2)
  box(html)                  -> one team's box score table: player lines, team row, totals, checks
  match_header(html)         -> teams (with squad ids), score, start, game no., venue, quarter scores
  collect(divisions)         -> walks every date of each division, then opens each finished game's 數據 tab;
                                writes data/hbl/<season>/<division>/{standings,games}.json and box/<id>.json
  standouts(results)         -> who stood out: big scoring games, double-doubles, top scorer per team
  leaders(results)           -> per-game averages over everything collected so far

Kept: team, jersey number, name and the stat line, i.e. what the league itself publishes on these pages.
Not collected: roster pages (height, weight, school year), photos or anything else about the players.

Fetching is slow on purpose (one page at a time, a pause between pages) and only finished games without
a saved box score are opened, so a normal run touches a handful of pages.

  python sources/hbl.py collect [division ...]   # default: the divisions in ACTIVE
  python sources/hbl.py game <match id>          # one game, printed as JSON
  python sources/hbl.py standouts [division]     # from what is already saved
  python sources/hbl.py capture <match id>       # save the real page HTML under fixtures/hbl/live/
"""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import re
import sys
import time

from bs4 import BeautifulSoup

BASE = "https://hbl.com.tw"
LEAGUE_ID = 1
SEASON = {"id": 270, "label": "115"}        # 115學年度
TZ = "Asia/Taipei"
PAUSE = float(os.environ.get("HBL_PAUSE", "2.5"))   # seconds between page loads
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"

# eventId / divisionId come from the URL after picking a stage with 切換賽事 on the 賽程戰績 page.
DIVISIONS = {
    952: {"event": 628, "gender": "boys", "stage": "資格賽", "name": "甲級男生組 資格賽"},
    963: {"event": 628, "gender": "boys", "stage": "預賽", "name": "甲級男生組 預賽"},
    981: {"event": 628, "gender": "boys", "stage": "複賽", "name": "甲級男生組 複賽"},
    964: {"event": 629, "gender": "girls", "stage": "預賽", "name": "甲級女生組 預賽"},
}
ACTIVE = [981, 964]

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "hbl" / SEASON["label"]

FINAL = "已結束"
BOX_COLS = {  # box score header -> key
    "#": "number", "姓名": "name", "MIN": "min", "PTS": "pts", "FGM-A": "fg", "3PM-A": "fg3", "FTM-A": "ft",
    "OREB": "oreb", "DREB": "dreb", "REB": "reb", "AST": "ast", "STL": "stl", "BLK": "blk", "TO": "tov",
    "PF": "pf", "+/-": "plus_minus", "eFF": "eff",
}
COUNTS = ("pts", "oreb", "dreb", "reb", "ast", "stl", "blk", "tov", "pf", "plus_minus", "eff")
PAIRS = ("fg", "fg3", "ft")


# ------------------------------------------------------------------ small helpers
def _soup(html):
    return BeautifulSoup(html, "html.parser")


def _text(el):
    """Visible text with icon-font glyphs (private-use characters) removed and spaces collapsed."""
    if not el:
        return ""
    t = re.sub(r"[\ue000-\uf8ff]", " ", el.get_text(" ", strip=True))
    return re.sub(r"\s+", " ", t).strip()


def _int(s):
    s = str(s or "").strip().replace(",", "")
    return int(s) if re.fullmatch(r"[-+]?\d+", s) else 0


def _pair(s):
    m = re.fullmatch(r"(\d+)\s*-\s*(\d+)", str(s or "").strip())
    return [int(m.group(1)), int(m.group(2))] if m else [0, 0]


def _seconds(s):
    m = re.fullmatch(r"(\d+):(\d{2})", str(s or "").strip())
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def _table(table):
    """Header texts and body rows (cell texts) of a table, wherever the header row sits."""
    rows = table.find_all("tr")
    if not rows:
        return [], []
    head_i = next((i for i, r in enumerate(rows) if r.find("th")), 0)
    header = [_text(c) for c in rows[head_i].find_all(["th", "td"])]
    body = [[_text(c) for c in r.find_all(["td", "th"])] for i, r in enumerate(rows) if i != head_i]
    return header, [b for b in body if any(b)]


def _squad_id(a):
    m = re.search(r"/squad/(\d+)", a.get("href", "")) if a else None
    return int(m.group(1)) if m else None


# ------------------------------------------------------------------ schedule page
def standings(html):
    """[{group, rows:[{rank, team, team_id, gp, w, l, pct, gb, streak}]}] from every 戰績 table."""
    out = []
    for t in _soup(html).find_all("table"):
        header, _ = _table(t)
        if "勝W" not in header or "隊伍" not in header:
            continue
        col = {h: i for i, h in enumerate(header)}
        head = t.find_previous(["h1", "h2", "h3", "h4"])
        rows = []
        for tr in t.find_all("tr"):
            cells = tr.find_all("td")
            if len(cells) < len(header):
                continue
            c = [_text(x) for x in cells]
            streak = re.search(r"(\d+)\s*連(勝|敗)", c[col["連續記錄"]]) if "連續記錄" in col else None
            gb = c[col["勝差"]] if "勝差" in col else ""
            rows.append({
                "rank": _int(c[col["排名"]]), "team": cells[col["隊伍"]].get_text(strip=True),
                "team_id": _squad_id(cells[col["隊伍"]].find("a")),
                "gp": _int(c[col["出賽"]]), "w": _int(c[col["勝W"]]), "l": _int(c[col["敗L"]]),
                "pct": c[col["勝率%"]] if "勝率%" in col else None,
                "gb": 0.0 if gb in ("-", "") else float(gb),
                "streak": (("W" if streak.group(2) == "勝" else "L") + streak.group(1)) if streak else None,
            })
        out.append({"group": re.sub(r"\s+", "", _text(head)) if head else None, "rows": rows})
    return out


def date_tabs(html):
    """Date buttons as shown: [("12/19（週六）", games that day)]."""
    out = []
    for b in _soup(html).find_all("button"):
        m = re.match(r"(\d{1,2}/\d{1,2}（週.）)\s*(\d+)?", _text(b))
        if m:
            out.append((m.group(1), int(m.group(2) or 0)))
    return out


CARD = re.compile(r"(\d{4}-\d{2}-\d{2})\s*\([^)]*\)\s*(\d{1,2}:\d{2})\s*#\s*(\w+)\s*(.*)")


def _quarters(table):
    """[(team, [period points...], total)] from a 隊伍 Q1..Q4 [OT..] [得分] table, plus period labels."""
    header, body = _table(table)
    labels = [h for h in header[1:] if re.fullmatch(r"Q\d|OT\d*", h)]
    has_total = "得分" in header
    teams = []
    for r in body:
        nums = [_int(x) for x in r[1:1 + len(labels)]]
        total = _int(r[header.index("得分")]) if has_total and len(r) > header.index("得分") else sum(nums)
        teams.append((r[0], nums, total))
    return labels, teams


def games(html):
    """Game cards on the schedule page. The first team on a card is the away side (客場)."""
    out = []
    for a in _soup(html).find_all("a", href=re.compile(r"^/match/\d+")):
        table = a.find("table")
        if not table:
            continue
        info = BeautifulSoup(str(a), "html.parser")
        info.find("table").decompose()
        m = CARD.search(_text(info))
        if not m:
            continue
        rest = m.group(4).split()
        status = rest[-1] if rest and re.search(r"(結束|開始|進行中|比賽中|延賽|取消|延期)$", rest[-1]) else None
        venue = " ".join(rest[:-1] if status else rest) or None
        labels, teams = _quarters(table)
        g = {"id": int(a["href"].split("/")[2]), "start": f"{m.group(1)}T{int(m.group(2).split(':')[0]):02d}:{m.group(2).split(':')[1]}",
             "game_no": m.group(3), "venue": venue, "status": status, "final": status == FINAL,
             "periods": labels}
        for side, t in zip(("away", "home"), teams):
            g[side] = t[0]
            g[f"{side}_score"] = t[2] if (status and status != "未開始") else None
            g[f"{side}_periods"] = t[1]
        out.append(g)
    return out


# ------------------------------------------------------------------ match page
def box(html):
    """One team's box score table (the 數據 tab shows one team at a time)."""
    t = _soup(html).find("table")
    header, body = _table(t)
    col = {BOX_COLS[h]: i for i, h in enumerate(header) if h in BOX_COLS}
    players, team_row, totals = [], {}, {}
    for r in body:
        get = lambda k: r[col[k]] if k in col and col[k] < len(r) else ""  # noqa: E731
        label = get("name")
        if label == "隊伍":
            team_row = {k: _int(get(k)) for k in ("oreb", "dreb", "reb", "tov")}
            continue
        if label == "累計":
            totals = {k: _int(get(k)) for k in COUNTS if k not in ("plus_minus", "eff")}
            totals.update({k: _pair(get(k)) for k in PAIRS})
            continue
        if not label:
            continue
        mins = get("min")
        p = {"number": get("number"), "name": label.lstrip("*").strip(), "starter": label.startswith("*"),
             "dnp": mins.upper() == "DNP", "seconds": _seconds(mins)}
        p.update({k: _int(get(k)) for k in COUNTS})
        p.update({k: _pair(get(k)) for k in PAIRS})
        p["fg2"] = [p["fg"][0] - p["fg3"][0], p["fg"][1] - p["fg3"][1]]
        players.append(p)
    pts = sum(p["pts"] for p in players)
    reb = sum(p["reb"] for p in players) + team_row.get("reb", 0)
    checks = {
        "points": bool(totals) and pts == totals.get("pts"),
        "rebounds": bool(totals) and reb == totals.get("reb"),
        "lines": all(p["pts"] == 2 * p["fg2"][0] + 3 * p["fg3"][0] + p["ft"][0] for p in players),
    }
    return {"players": players, "team": team_row, "totals": totals, "checks": checks}


def match_header(html):
    s = _soup(html)
    main = s.find("main") or s
    links = [a for a in main.find_all("a", href=re.compile(r"/squad/\d+"))][:2]
    title = _text(s.find("title"))
    score = re.search(r"(\d+)\s*:\s*(\d+)", title)
    t = main.find("time")
    when = re.search(r"(\d{4}-\d{2}-\d{2})\s*\([^)]*\)\s*(\d{1,2}):(\d{2})", _text(t)) if t else None
    info = main.find(string=re.compile(r"場次"))
    game_no, venue = None, None
    if info:
        para = info.find_parent("p") or info.parent
        m = re.search(r"場次\s*(\w+)\s*(.*)", _text(para))
        if m:
            game_no, venue = m.group(1), (m.group(2).strip() or None)
    status = main.find(string=re.compile(r"^(已結束|未開始|比賽中|進行中)$"))
    table = next((x for x in main.find_all("table") if "隊伍" in _table(x)[0]), None)
    labels, teams = _quarters(table) if table else ([], [])
    h = {"start": f"{when.group(1)}T{int(when.group(2)):02d}:{when.group(3)}" if when else None,
         "game_no": game_no, "venue": venue, "status": status.strip() if status else None, "periods": labels}
    for i, side in enumerate(("away", "home")):
        a = links[i] if i < len(links) else None
        h[side] = a.get_text(strip=True) if a else (teams[i][0] if i < len(teams) else None)
        h[f"{side}_id"] = _squad_id(a)
        h[f"{side}_score"] = int(score.group(i + 1)) if score else None
        h[f"{side}_periods"] = teams[i][1] if i < len(teams) else []
    h["final"] = h["status"] == FINAL
    return h


def result(header, away_box, home_box):
    """Join the header and both box scores; is_final only when every check adds up."""
    r = dict(header)
    r["league"] = "hbl"
    r["box"] = {"away": away_box, "home": home_box}
    checks = {}
    for side, b in (("away", away_box), ("home", home_box)):
        for k, ok in b["checks"].items():
            checks[f"{side}_{k}"] = ok
        checks[f"{side}_score"] = b["totals"].get("pts") == header.get(f"{side}_score")
        checks[f"{side}_periods"] = sum(header.get(f"{side}_periods") or []) == header.get(f"{side}_score")
    r["checks"] = checks
    r["is_final"] = bool(header.get("final")) and all(checks.values())
    return r


# ------------------------------------------------------------------ standouts (data for posts, no text)
def _dd(p):
    return sum(1 for k in ("pts", "reb", "ast", "stl", "blk") if p[k] >= 10)


def standouts(results, big_game=25):
    """Per game: each team's top scorer, plus any big scoring game, double-double or triple-double."""
    out = []
    for r in results:
        for side in ("away", "home"):
            ps = [p for p in r["box"][side]["players"] if not p["dnp"]]
            if not ps:
                continue
            top = max(ps, key=lambda p: (p["pts"], p["eff"]))
            for p in ps:
                tags = []
                if p is top:
                    tags.append("top_scorer")
                if p["pts"] >= big_game:
                    tags.append("big_game")
                n = _dd(p)
                if n >= 3:
                    tags.append("triple_double")
                elif n == 2:
                    tags.append("double_double")
                if tags:
                    won = (r.get(f"{side}_score") or 0) > (r.get(("home" if side == "away" else "away") + "_score") or 0)
                    out.append({"game_id": r["id"], "date": (r.get("start") or "")[:10], "team": r[side],
                                "opponent": r["home" if side == "away" else "away"], "won": won,
                                "name": p["name"], "number": p["number"], "tags": tags,
                                **{k: p[k] for k in ("pts", "reb", "ast", "stl", "blk", "eff")},
                                "fg": p["fg"], "fg3": p["fg3"], "ft": p["ft"]})
    return sorted(out, key=lambda x: (-x["pts"], -x["eff"]))


def leaders(results, min_games=2):
    """Per-game averages for every player with at least min_games played, best scorer first."""
    agg = {}
    for r in results:
        for side in ("away", "home"):
            for p in r["box"][side]["players"]:
                if p["dnp"]:
                    continue
                a = agg.setdefault((r[side], p["name"]), {"team": r[side], "name": p["name"], "number": p["number"],
                                                          "gp": 0, **{k: 0 for k in ("pts", "reb", "ast", "stl", "blk")},
                                                          "high": 0})
                a["gp"] += 1
                a["high"] = max(a["high"], p["pts"])
                for k in ("pts", "reb", "ast", "stl", "blk"):
                    a[k] += p[k]
    out = []
    for a in agg.values():
        if a["gp"] >= min_games:
            out.append({**a, **{f"{k}_pg": round(a[k] / a["gp"], 1) for k in ("pts", "reb", "ast", "stl", "blk")}})
    return sorted(out, key=lambda x: (-x["pts_pg"], -x["reb_pg"]))


# ------------------------------------------------------------------ browser (only used when collecting)
class Site:
    """One headless Chromium page in Taiwan time, with a pause after every load."""

    def __enter__(self):
        from playwright.sync_api import sync_playwright  # imported here so the parsers need no browser
        self._pw = sync_playwright().start()
        exe = os.environ.get("CHROME_PATH")
        self._b = self._pw.chromium.launch(executable_path=exe if exe and os.path.exists(exe) else None,
                                           args=["--no-sandbox"])
        ctx = self._b.new_context(locale="zh-TW", timezone_id=TZ, user_agent=UA, viewport={"width": 1280, "height": 1600})
        self.page = ctx.new_page()
        return self

    def __exit__(self, *exc):
        self._b.close()
        self._pw.stop()

    def settle(self):
        try:
            self.page.wait_for_load_state("networkidle", timeout=20000)
        except Exception:  # noqa: BLE001  (a slow tracker must not stop the run)
            pass
        time.sleep(PAUSE)

    def open(self, path, wait_for="main"):
        self.page.goto(BASE + path, wait_until="domcontentloaded", timeout=60000)
        self.page.wait_for_selector(wait_for, timeout=30000)
        self.settle()
        return self.page.content()


def schedule_url(division):
    d = DIVISIONS[division]
    return f"/page/76?leagueId={LEAGUE_ID}&seasonId={SEASON['id']}&eventId={d['event']}&divisionId={division}"


def fetch_schedule(site, division):
    """Standings plus every game card, clicking through each date button."""
    pg = site.page
    first = site.open(schedule_url(division), wait_for="table")
    prev = pg.get_by_role("button", name="上一步")
    for _ in range(30):                                   # rewind to the earliest dates
        if not prev.count() or not prev.first.is_enabled():
            break
        prev.first.click()
        site.settle()
    found, done = {}, set()
    date_btn = re.compile(r"^\d{1,2}/\d{1,2}（週")
    for _ in range(30):
        btns = pg.get_by_role("button", name=date_btn)
        for i in range(btns.count()):
            label = btns.nth(i).inner_text().split()[0]
            if label in done:
                continue
            btns.nth(i).click()
            site.settle()
            done.add(label)
            for g in games(pg.content()):
                found[g["id"]] = g
        nxt = pg.get_by_role("button", name="下一步")
        if not nxt.count() or not nxt.first.is_enabled():
            break
        nxt.first.click()
        site.settle()
    return standings(first), sorted(found.values(), key=lambda g: (g["start"], g["game_no"]))


def fetch_game(site, match_id):
    """Header and both teams' box scores from the 數據 tab."""
    pg = site.page
    header = match_header(site.open(f"/match/{match_id}"))
    header["id"] = match_id
    pg.get_by_role("tab", name="數據").click()
    panel = pg.get_by_role("tabpanel", name="數據")
    panel.locator("table").first.wait_for(timeout=30000)
    site.settle()
    buttons = panel.get_by_role("group").first.get_by_role("button")
    boxes = {}
    for i in range(buttons.count()):
        name = buttons.nth(i).inner_text().strip()
        buttons.nth(i).click()
        site.settle()
        side = "away" if name == header["away"] else "home" if name == header["home"] else ("away", "home")[i]
        boxes[side] = box(panel.locator("table").first.evaluate("e => e.outerHTML"))
    return result(header, boxes.get("away", box("<table></table>")), boxes.get("home", box("<table></table>")))


# ------------------------------------------------------------------ storage
def _write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def saved_results(division):
    d = DATA / str(division) / "box"
    return [_read(p, None) for p in sorted(d.glob("*.json"))] if d.exists() else []


def collect(divisions=None, max_games=40, site=None):
    """Refresh standings and schedule, then fetch box scores for finished games not saved yet."""
    divisions = divisions or ACTIVE
    summary = {}
    own = site is None
    ctx = Site() if own else None
    s = ctx.__enter__() if own else site
    try:
        for div in divisions:
            folder = DATA / str(div)
            table, schedule = fetch_schedule(s, div)
            meta = {"division": div, **DIVISIONS[div], "season": SEASON["label"],
                    "updated": dt.datetime.now().isoformat(timespec="minutes")}
            _write(folder / "standings.json", {**meta, "groups": table})
            _write(folder / "games.json", {**meta, "games": schedule})
            new, failed = [], []
            for g in [g for g in schedule if g["final"]]:
                path = folder / "box" / f"{g['id']}.json"
                old = _read(path, None)
                if old and old.get("is_final"):
                    continue
                if len(new) + len(failed) >= max_games:
                    break
                try:
                    r = fetch_game(s, g["id"])
                except Exception as e:  # noqa: BLE001  (one bad page should not lose the rest)
                    failed.append({"id": g["id"], "error": repr(e)[:200]})
                    continue
                r["division"], r["stage"] = div, DIVISIONS[div]["stage"]
                _write(path, r)
                (new if r["is_final"] else failed).append(g["id"] if r["is_final"] else {"id": g["id"], "checks": r["checks"]})
            summary[div] = {"games": len(schedule), "final": sum(g["final"] for g in schedule),
                            "new_boxes": new, "problems": failed}
    finally:
        if own:
            ctx.__exit__(None, None, None)
    return summary


def capture(match_id, division=None):
    """Save the real rendered HTML of a game (and a schedule page) so fixtures can be refreshed."""
    out = ROOT / "fixtures" / "hbl" / "live"
    out.mkdir(parents=True, exist_ok=True)
    with Site() as s:
        (out / f"match_{match_id}.html").write_text(s.open(f"/match/{match_id}"), encoding="utf-8")
        s.page.get_by_role("tab", name="數據").click()
        panel = s.page.get_by_role("tabpanel", name="數據")
        panel.locator("table").first.wait_for(timeout=30000)
        s.settle()
        buttons = panel.get_by_role("group").first.get_by_role("button")
        for i, side in zip(range(buttons.count()), ("away", "home")):
            buttons.nth(i).click()
            s.settle()
            (out / f"box_{match_id}_{side}.html").write_text(panel.locator("table").first.evaluate("e => e.outerHTML"),
                                                              encoding="utf-8")
        if division:
            (out / f"schedule_{division}.html").write_text(s.open(schedule_url(division), wait_for="table"), encoding="utf-8")
    return sorted(p.name for p in out.iterdir())


if __name__ == "__main__":
    cmd, args = (sys.argv[1] if len(sys.argv) > 1 else "collect"), sys.argv[2:]
    if cmd == "collect":
        print(json.dumps(collect([int(a) for a in args] or None), ensure_ascii=False, indent=1))
    elif cmd == "game":
        with Site() as site:
            print(json.dumps(fetch_game(site, int(args[0])), ensure_ascii=False, indent=1))
    elif cmd == "standouts":
        rs = [r for d in ([int(a) for a in args] or ACTIVE) for r in saved_results(d)]
        print(json.dumps({"standouts": standouts(rs)[:20], "leaders": leaders(rs)[:15]}, ensure_ascii=False, indent=1))
    elif cmd == "capture":
        print(capture(int(args[0]), int(args[1]) if len(args) > 1 else None))
    else:
        sys.exit(__doc__)
