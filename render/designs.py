"""
Design exploration: the same game rendered as cover in many distinct styles.
No logos or photos: type, colour, geometry and data only.

    python designs.py <data.json> <plan.json> <out_dir>
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import sys

sys.path[:0] = [str(pathlib.Path(__file__).parent), str(pathlib.Path(__file__).parent.parent / "tpbl")]
import render as R  # noqa: E402

FS = R.FONTS
CSS = R.CSS + "".join(R.font_face(n, FS / p, w) for n, p, w in [
    ("Oswald", "oswald/files/oswald-latin-700-normal.woff2", 700),
    ("Bebas", "bebas-neue/files/bebas-neue-latin-400-normal.woff2", 400),
    ("VT323", "vt323/files/vt323-latin-400-normal.woff2", 400),
    ("Playfair", "playfair-display/files/playfair-display-latin-900-normal.woff2", 900),
    ("Plex", "ibm-plex-mono/files/ibm-plex-mono-latin-700-normal.woff2", 700),
    ("Archivo", "archivo-black/files/archivo-black-latin-400-normal.woff2", 400),
    ("Grotesk", "space-grotesk/files/space-grotesk-latin-700-normal.woff2", 700),
    ("Bungee", "bungee/files/bungee-latin-400-normal.woff2", 400),
]) + """
.sans{font-family:'Noto Sans CJK TC',sans-serif}
.serif{font-family:'Noto Serif CJK TC',serif}
.nw{white-space:nowrap}
"""
LEAGUE_NAME = {"tpbl": "TPBL", "plg": "PLG", "tpvl": "TPVL", "tvl-men": "企業聯賽 男子組", "tvl-women": "企業聯賽 女子組"}
BAR = 0            # the old bottom league bar is gone (league tab at the top instead)


def lum(c):
    h = c.lstrip("#")
    r_, g_, b_ = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.299 * r_ + 0.587 * g_ + 0.114 * b_


def on_light(c):
    """Team colour usable as text/large numerals on a light page (darken pastel/yellow colours)."""
    if lum(c) < 150:
        return c
    h = c.lstrip("#")
    k = 150 / lum(c) * .8
    return "#" + "".join(f"{int(int(h[i:i + 2], 16) * k):02x}" for i in (0, 2, 4))


def on_dark(c):
    """Team colour usable as text on a dark page (lighten deep navy/purple)."""
    return c if lum(c) > 95 else R._lighten(c, .45)


def glow(c):
    """LED digit colour: the team colour, lifted until it reads as a lit bulb on the dark board."""
    for k in (0, .2, .35, .5, .65):
        x = R._lighten(c, k) if k else c
        if lum(x) >= 150:
            return x
    return R._lighten(c, .65)


def league_bar(g):
    """Covers: the same league tab as the inner pages (top right) and a small handle at the bottom right.
    (Name kept from the old full-width bottom bar it replaced.)"""
    return R.league_tab(g["league"], g["date"]) + """<div class="nw" style="position:absolute;right:56px;bottom:40px;z-index:30;
 font-family:Chakra;font-size:30px;letter-spacing:1px;color:#fff;background:rgba(10,10,13,.55);padding:6px 14px;border-radius:8px">@pro_sport.taiwan</div>"""


def short_sub(text, limit=24):
    """Keep whole clauses until ~24 characters, so the subline stays >= 38 px on one line."""
    out = ""
    for part in text.split("　"):
        nxt = (out + " ・ " + part) if out else part
        if len(nxt) > limit and out:
            break
        out = nxt
    return out


def game(data_path, plan_path):
    r = json.loads(pathlib.Path(data_path).read_text(encoding="utf-8"))
    plan = json.loads(pathlib.Path(plan_path).read_text(encoding="utf-8"))
    return game_from(r, plan["cover"])


def _win_cell(t):
    bg = t["main"] if R.contrast(t["main"]) >= 1.6 else t["acc"]
    return f"background:{bg};color:{R._ink(bg)};font-weight:700;"


def chip(t, size=None):
    """A team label on a cover: the team name styled as its badge (render.team_badge)."""
    return R.team_badge(t.get("key"), t["short"], t["main"], size)

def _close(a, b):
    """Two field colours a viewer would not tell apart at a glance."""
    ha, hb = a.lstrip("#"), b.lstrip("#")
    return sum((int(ha[i:i + 2], 16) - int(hb[i:i + 2], 16)) ** 2 for i in (0, 2, 4)) ** .5 < 90


def _teams(r, win, lose):
    """Both teams' colours, after the away-kit rule (render.team_colours): if the two teams would
    look alike, the away team plays in another colour of its own palette."""
    tc = R.team_colours(r)

    def team(s):
        name, main, one = tc[s]
        return {"side": s, "short": name, "name": r[s]["name"], "main": main, "acc": one,
                "score": r[s + "_score"], "ink": R._ink(main), "key": r[s].get("key")}
    t = {"away": team("away"), "home": team("home")}
    return {"away": t["away"], "home": t["home"], "W": t[win], "L": t[lose], "win": win}


def game_from(r, cover):
    """Everything a cover design needs. Every team-owned item carries its side ("away"/"home"),
    so designs colour it with that team's colours (see tests/test_designs.py)."""
    lg = r.get("league") or "tpbl"
    volley = r.get("sport") == "volleyball"
    win = "away" if r["away_score"] > r["home_score"] else "home"
    lose = "home" if win == "away" else "away"

    def team(s):
        name, main, acc = R.short(r, s)
        return {"side": s, "short": name, "name": r[s]["name"], "main": main, "acc": acc, "score": r[s + "_score"], "ink": R._ink(main)}

    box = [(s, p) for s in ("away", "home") for p in r.get("box", {}).get(s, [])]
    key = "points" if volley else "pts"
    s_, p = max(box, key=lambda x: x[1].get(key) or 0) if box else (None, {})
    if volley:
        line = f"{p.get('points', 0)} 分（攻擊 {p.get('attack', 0)}、攔網 {p.get('block', 0)}、發球 {p.get('ace', 0)}）"
    else:
        line = " ".join([f"{p.get('pts', 0)} 分"] + [f"{p[k]} {lab}" for k, lab in (("reb", "籃板"), ("ast", "助攻")) if p.get(k)])
    d = r["date"]
    return {
        "league": lg, "badge": LEAGUE_NAME.get(lg, lg.upper()), "volley": volley,
        "date": d.replace("-", "."), "md": f"{int(d[5:7])}/{int(d[8:10])}", "weekday": r.get("weekday", ""),
        "venue": r.get("venue") or "", "att": r.get("attendance"),
        "head": cover[0], "sub": short_sub(cover[1]),
        **_teams(r, win, lose),
        "periods": [(p_["label"], p_["away_pts"], p_["home_pts"], p_["away_total"], p_["home_total"]) for p_ in r["periods"]],
        "star": ({"name": p.get("name", ""), "side": s_, "team": R.short(r, s_)[0], "line": line, "pts": p.get(key, 0)}
                 if s_ and p.get(key) else None),
        "unit": "局" if volley else "節",
    }


def star_team(g):
    """The team the star player plays for: their info is drawn in that team's colours."""
    return g[g["star"]["side"]]


def per_label(g, lab):
    return lab if not g["volley"] else lab.replace("S", "第") + "局"


def line_table(g, cls="", cell="", head_style="", hi=None):
    """Generic line score: header row + away/home rows. hi(side,i) -> style for winners."""
    heads = "".join(f"<td style='{head_style}'>{p[0]}</td>" for p in g["periods"])
    rows = ""
    for s in ("away", "home"):
        t = g[s]
        cells = ""
        for i, p in enumerate(g["periods"]):
            v = p[1] if s == "away" else p[2]
            o = p[2] if s == "away" else p[1]
            st = hi(s, v > o) if hi else ""
            cells += f"<td style='{cell}{st}'>{v}</td>"
        rows += f"<tr data-team='{s}'><td style='text-align:left;{cell}'>{t['short']}</td>{cells}<td style='{cell}font-weight:900'>{t['score']}</td></tr>"
    return f"<table class='{cls}' style='width:100%;border-collapse:collapse;text-align:center;color:inherit;font-size:inherit'><tr><td></td>{heads}<td style='{head_style}'>T</td></tr>{rows}</table>"


def foot_text(g):
    att = f" ・ 觀眾 {g['att']:,} 人" if g.get("att") else ""
    return f"{g['venue']}{att}"



# ---------------------------------------------------------------- 01 LED scoreboard
def led(g):
    dots = "background-image:radial-gradient(circle,rgba(0,0,0,0) 0 3.3px,rgba(6,6,6,.55) 3.7px);background-size:8px 8px"

    def digits(n, col, dim):
        return f"""<div style="position:relative;display:inline-block;font-family:VT323;font-size:220px;line-height:.78;color:{col};opacity:{.6 if dim else 1};
 text-shadow:0 0 18px {col}aa,0 0 44px {col}66"><span data-a="count:.7:1.3{'' if dim else '|glow:0:0'}" data-gc="{col}" data-gs=".45" style="display:inline-block">{n}</span><div style="position:absolute;inset:0;{dots}"></div></div>"""
    rows = ""
    for s in ("away", "home"):
        t = g[s]
        won = s == g["win"]
        rows += f"""<div data-team="{s}" data-a="slideL:{.45 if s == 'away' else .6}:.55" style="display:flex;align-items:center;justify-content:space-between;padding:12px 36px;border-bottom:4px solid #222">
 <div style="display:flex;align-items:center;gap:24px"><div style="width:28px;height:120px;background:{t['main']};box-shadow:0 0 26px {t['main']}"></div>
  <div class="sans nw" style="font-size:112px;font-weight:900;color:{'#fff' if won else '#8a8a8a'}">{t['short']}</div></div>
 {digits(t['score'], glow(t['main']), not won)}</div>"""
    ls = line_table(g, cell="font-family:VT323;font-size:58px;padding:2px 0;color:#9a9a9a;",
                    head_style="font-family:VT323;font-size:42px;color:#777",
                    hi=lambda s, w: f"color:{g[s]['acc']};" if w else "")
    return f"""<div class="slide" style="background:#0b0b0b">
<div class="bg" style="background:radial-gradient(ellipse at 50% 0%,#2a2a2a,#0b0b0b 60%)"></div>
<div data-a="flicker:0:.8" style="position:absolute;left:48px;top:52px;font-family:VT323;font-size:60px;color:#ff3b2f;letter-spacing:6px;text-shadow:0 0 16px #ff3b2f">● FINAL</div>
<div data-a="fadeUp:.15:.5" style="position:absolute;left:48px;right:48px;top:130px;background:#141414;border:6px solid #2b2b2b;border-radius:18px;box-shadow:inset 0 0 60px #000">
 {rows}<div class="sans" data-a="fadeUp:1.4:.5" style="padding:14px 36px 20px;font-size:40px;color:#bbb">{ls}</div></div>
<div data-a="fadeUp:1.8:.6" style="position:absolute;left:48px;right:48px;top:870px">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 88, 980)}px;font-weight:900">{g['head']}</div>
 <div class="sans nw" style="font-size:{max(38, R.fit(g['sub'], 42, 980))}px;color:#cfcfcf;margin-top:14px">{g['sub']}</div>
 {f"""<div data-team="{g['star']['side']}" class="sans nw" style="font-size:{max(32, R.fit(star_team(g)['short'] + g['star']['name'] + g['star']['line'] + '★　 ', 40, 760))}px;margin-top:26px;color:#fff">{chip(star_team(g))} ★ {g['star']['name']}　{g['star']['line']}</div>""" if g['star'] else ''}</div>
{league_bar(g)}</div>"""


# ---------------------------------------------------------------- 02 Swiss
def swiss(g):
    W, L = g["W"], g["L"]
    nd = max(len(str(W["score"])), len(str(L["score"])))
    big = 380 if nd < 3 else 290
    per = "".join(f"""<div style="flex:1;border-left:4px solid #111;padding-left:14px">
<div style="font-family:Grotesk;font-size:34px;color:#666">{p[0]}</div>
<div style="font-family:Grotesk;font-size:56px;font-weight:700;line-height:1.1">
 <span data-team="away" style="color:{on_light(g['away']['main'])}">{p[1]}</span><br><span data-team="home" style="color:{on_light(g['home']['main'])}">{p[2]}</span></div></div>""" for p in g["periods"])
    num = lambda t, top, dim: f"""<div data-team="{t['side']}" style="position:absolute;left:52px;top:{top}px;font-family:Grotesk;font-weight:700;font-size:{big}px;line-height:.8;letter-spacing:-14px;color:{on_light(t['main'])};opacity:{.55 if dim else 1}">{t['score']}</div>"""  # noqa: E731
    name = lambda t, top, lab: f"""<div data-team="{t['side']}" style="position:absolute;left:{110 + big * .55 * nd:.0f}px;right:52px;top:{top}px"><div class="sans" style="font-size:36px;color:#666">{lab}</div>
<div class="sans nw" style="font-size:112px;font-weight:900;line-height:1.05;border-bottom:16px solid {t['main']};display:inline-block">{t['short']}</div></div>"""  # noqa: E731
    return f"""<div class="slide" style="background:#f4f3ef;color:#111">
<div style="position:absolute;left:52px;right:52px;top:50px;font-family:Grotesk;font-size:40px;font-weight:700">終場 Final</div>
<div style="position:absolute;left:52px;right:52px;top:112px;border-top:12px solid #111"></div>
{num(W, 160, False)}{num(L, 160 + big * .82 + 20, True)}
{name(W, 175, '勝')}{name(L, 175 + big * .82 + 20, '負')}
<div style="position:absolute;left:52px;right:52px;top:{160 + 2 * big * .82 + 60:.0f}px;border-top:4px solid #111;padding-top:20px">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 82, 976)}px;font-weight:900">{g['head']}</div>
 <div class="sans nw" style="font-size:{max(38, R.fit(g['sub'], 42, 976))}px;color:#333;margin-top:10px">{g['sub']}</div></div>
<div style="position:absolute;left:52px;right:52px;top:1050px;display:flex">{per}</div>
{league_bar(g)}</div>"""


# ---------------------------------------------------------------- 03 Newspaper front page
def newspaper(g):
    W, L = g["W"], g["L"]
    ls = line_table(g, cell="font-family:Playfair;font-size:44px;padding:4px 0;border-bottom:1px solid #aaa;",
                    head_style="font-family:Playfair;font-size:32px;color:#555;border-bottom:3px solid #161412",
                    hi=lambda s, w: f"color:{on_light(g[s]['main'])};font-weight:900;" if w else "color:#777;")
    row = lambda t, dim: f"""<div data-team="{t['side']}" style="display:flex;align-items:center;justify-content:space-between;{'color:#7a736a' if dim else ''}">
 <span style="display:flex;align-items:center;gap:18px"><span style="width:30px;height:96px;background:{t['main']}"></span><span class="serif nw" style="font-size:100px;font-weight:900">{t['short']}</span></span>
 <span style="font-family:Playfair;font-size:180px;line-height:1;color:{'inherit' if dim else on_light(t['main'])}">{t['score']}</span></div>"""  # noqa: E731
    return f"""<div class="slide" style="background:#efe9dc;color:#161412">
<div style="position:absolute;left:48px;right:48px;top:40px;text-align:left;border-bottom:4px double #161412;padding-bottom:8px">
 <div class="serif" style="font-size:92px;font-weight:900;letter-spacing:22px;line-height:1.15">球場日報</div>
 <div class="serif" style="font-size:34px">{g['date']} {g['weekday']}　賽果特刊</div></div>
<div style="position:absolute;left:48px;right:48px;top:250px">
 <div class="serif nw" style="font-size:{R.fit(g['head'], 112, 940)}px;font-weight:900;line-height:1.15">{g['head']}</div>
 <div class="serif nw" style="font-size:{max(38, R.fit(g['sub'], 42, 984))}px;margin-top:10px;color:#3a3530">{g['sub']}</div></div>
<div style="position:absolute;left:48px;right:48px;top:470px;border-top:2px solid #161412;padding-top:14px">{row(W, False)}{row(L, True)}</div>
<div style="position:absolute;left:48px;right:48px;top:900px" class="serif">{ls}</div>
{league_bar(g)}</div>"""


# ---------------------------------------------------------------- 04 Japanese sports paper
def sportspaper(g):
    W, L = g["W"], g["L"]
    hi, light = W["main"], W["acc"]
    vert = W["short"] + "勝"
    vs = min(215, 940 // len(vert))
    return f"""<div class="slide" style="background:#fffdf6;color:#111">
<div data-team="{W['side']}" style="position:absolute;left:0;right:0;top:22px;height:130px;background:{hi};display:flex;align-items:center;padding:0 48px">
 <div class="sans" style="font-size:72px;font-weight:900;color:{W['ink']};letter-spacing:8px">終場速報</div></div>
<div data-team="{W['side']}" style="position:absolute;right:92px;top:185px;writing-mode:vertical-rl;font-size:{vs}px;font-weight:900;line-height:1;
 color:#111;text-shadow:10px 10px 0 {light}">{vert}</div>
<div style="position:absolute;left:48px;top:190px;width:{1000 - vs - 80}px">
 <div style="display:flex;align-items:baseline;gap:16px">
  <span data-team="{W['side']}" style="font-family:Oswald;font-size:{280 if len(str(W['score'])) < 3 else 210}px;line-height:.85;color:{on_light(hi)}">{W['score']}</span>
  <span style="font-family:Oswald;font-size:100px">-</span>
  <span data-team="{L['side']}" style="font-family:Oswald;font-size:{190 if len(str(L['score'])) < 3 else 140}px;line-height:.85;color:{on_light(L['main'])}">{L['score']}</span></div>
 <div class="sans nw" style="font-size:64px;font-weight:900;margin-top:18px"><span data-team="{W['side']}" style="color:{on_light(W['main'])}">{W['short']}○</span>　<span data-team="{L['side']}" style="color:{on_light(L['main'])}">{L['short']}●</span></div></div>
<div style="position:absolute;left:40px;top:620px;width:{1000 - vs - 40}px;background:#111;color:#fff;padding:22px 26px;transform:rotate(-2deg)">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 80, 1000 - vs - 100)}px;font-weight:900;line-height:1.15">{g['head']}</div></div>
{star_block_04(g)}
<div class="sans nw" style="position:absolute;left:48px;right:48px;top:1120px;font-size:{max(38, R.fit(g['sub'], 42, 984))}px;color:#333">{g['sub']}</div>
{league_bar(g)}</div>"""


def star_block_04(g):
    if not g["star"]:
        return ""
    t = star_team(g)
    return f"""<div data-team="{t['side']}" style="position:absolute;left:48px;top:830px;right:48px;border-left:18px solid {t['main']};padding-left:24px">
 <div class="sans" style="font-size:40px;color:{on_light(t['main'])};font-weight:900">殊勳 · {t['short']}</div>
 <div class="sans nw" style="font-size:84px;font-weight:900;line-height:1.1;color:{on_light(t['main'])}">{g['star']['name']}</div>
 <div class="sans nw" style="font-size:42px;margin-top:4px">{g['star']['line']}</div></div>"""


# ---------------------------------------------------------------- 05 Neo-brutalist
def brutal(g):
    W, L = g["W"], g["L"]
    box = "border:6px solid #111;box-shadow:14px 14px 0 #111"
    return f"""<div class="slide" style="background:#f1efe8;color:#111">
<div style="position:absolute;left:44px;top:52px;{box};background:#fff;padding:6px 24px;font-family:Archivo;font-size:48px">FINAL 終場</div>
<div style="position:absolute;left:44px;right:58px;top:180px;{box};background:#fff;padding:20px 28px">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 88, 910)}px;font-weight:900;line-height:1.15">{g['head']}</div></div>
<div data-team="{W['side']}" style="position:absolute;left:44px;width:620px;top:400px;{box};background:{W['main']};color:{W['ink']};height:360px;padding:18px 28px">
 <div class="sans nw" style="font-size:108px;font-weight:900">{W['short']}</div>
 <div style="font-family:Archivo;font-size:210px;line-height:.9;position:absolute;right:26px;bottom:14px">{W['score']}</div></div>
<div data-team="{L['side']}" style="position:absolute;left:44px;width:620px;top:800px;{box};background:{L['main']};color:{L['ink']};height:280px;padding:18px 28px">
 <div class="sans nw" style="font-size:92px;font-weight:900;opacity:.85">{L['short']}</div>
 <div style="font-family:Archivo;font-size:160px;line-height:.9;position:absolute;right:26px;bottom:14px;opacity:.85">{L['score']}</div>
 <div style="position:absolute;inset:0;background:repeating-linear-gradient(135deg,rgba(255,255,255,.18) 0 6px,transparent 6px 22px)"></div></div>
{mvp_05(g, box)}
<div class="sans nw" style="position:absolute;left:44px;right:58px;top:1135px;font-size:{max(38, R.fit(g['sub'], 42, 976))}px">{g['sub']}</div>
{league_bar(g)}</div>"""


def mvp_05(g, box):
    if not g["star"]:
        return f"""<div style="position:absolute;left:706px;right:58px;top:400px;{box};background:#111;height:680px"></div>"""
    t = star_team(g)
    detail = g['star']['line'].split(' ', 1)[-1] if not g['volley'] else g['star']['line'].split('（')[-1].rstrip('）')
    return f"""<div data-team="{t['side']}" style="position:absolute;left:706px;right:58px;top:400px;{box};background:{t['main']};color:{t['ink']};height:680px;padding:24px">
 <div style="font-family:Archivo;font-size:40px">MVP · <span class="sans">{t['short']}</span></div>
 <div class="sans" style="font-size:66px;font-weight:900;line-height:1.1;margin-top:8px">{g['star']['name']}</div>
 <div style="font-family:Archivo;font-size:170px;line-height:1;margin-top:20px">{g['star']['pts']}</div>
 <div class="sans" style="font-size:44px">分</div>
 <div class="sans" style="font-size:36px;margin-top:24px;line-height:1.4;opacity:.85">{detail}</div></div>"""


# ---------------------------------------------------------------- 06 Broadcast score bar
def broadcast(g):
    a, h = g["away"], g["home"]
    bar = lambda t, al: f"""<div data-team="{t['side']}" style="flex:1 1 0;min-width:0;overflow:hidden;display:flex;align-items:center;justify-content:{al};background:{t['main']};padding:0 24px;height:170px;color:{t['ink']}">
<span class="sans nw" style="font-size:{R.fit(t['short'], 92, 250)}px;font-weight:900">{t['short']}</span></div>"""  # noqa: E731
    return f"""<div class="slide" style="background:#05070d">
<div class="bg" style="background:radial-gradient(ellipse at 50% 30%,{a['main']}55 0,transparent 55%),radial-gradient(ellipse at 50% 70%,{h['main']}44 0,transparent 55%),#05070d"></div>
<div class="bg" style="background:repeating-linear-gradient(0deg,rgba(255,255,255,.03) 0 2px,transparent 2px 6px)"></div>
<div style="position:absolute;left:0;right:0;top:120px;text-align:center;font-family:Oswald;font-size:56px;letter-spacing:16px;color:#dfe6f5">FINAL · 終場</div>
<div style="position:absolute;left:36px;right:36px;top:230px;display:flex;align-items:stretch;box-shadow:0 30px 80px rgba(0,0,0,.6)">
 {bar(a, 'flex-start')}
 <div style="display:flex;align-items:center;gap:16px;background:#0d1220;padding:0 18px;font-family:Oswald;font-size:{120 if max(len(str(a['score'])), len(str(h['score']))) < 3 else 104}px;color:#fff;border-top:8px solid #fff;flex:none">
  <span style="opacity:{1 if g['win'] == 'away' else .5}">{a['score']}</span><span style="font-size:60px;opacity:.4">–</span><span style="opacity:{1 if g['win'] == 'home' else .5}">{h['score']}</span></div>
 {bar(h, 'flex-end')}</div>
<div style="position:absolute;left:48px;right:48px;top:480px;text-align:center">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 90, 984)}px;font-weight:900">{g['head']}</div>
 <div class="sans nw" style="font-size:{max(38, R.fit(g['sub'], 42, 984))}px;color:#c9d3e6;margin-top:14px">{g['sub']}</div></div>
<div class="sans" style="position:absolute;left:48px;right:48px;top:740px;font-size:44px;color:#fff">
 {line_table(g, cell="font-family:Oswald;font-size:50px;color:#8f9ab3;padding:12px 0;background:rgba(255,255,255,.06);border-bottom:3px solid #05070d;",
             head_style="font-family:Oswald;font-size:36px;color:#c9d3e6;padding-bottom:8px", hi=lambda s, w: _win_cell(g[s]) if w else "")}</div>
{f"""<div data-team="{g['star']['side']}" class="sans nw" style="position:absolute;left:48px;right:48px;top:1080px;text-align:center;font-size:{max(32, R.fit(star_team(g)['short'] + g['star']['name'] + g['star']['line'] + '★　 ', 42, 800))}px;color:#fff">{chip(star_team(g))} ★ {g['star']['name']}　{g['star']['line']}</div>""" if g['star'] else ''}
{league_bar(g)}</div>"""


# ---------------------------------------------------------------- 07 Ticket stub
def ticket(g):
    W, L = g["W"], g["L"]
    return f"""<div class="slide" style="background:{L['main']}">
<div class="bg" style="background:linear-gradient(160deg,{W['main']} 0 45%,{L['main']} 45%)"></div>
<div class="bg" style="background:repeating-linear-gradient(135deg,rgba(0,0,0,.08) 0 20px,transparent 20px 40px)"></div>
<div data-a="drop:0:1.1" style="position:absolute;left:56px;right:56px;top:80px;height:1060px;background:#f8f2e4;border-radius:26px;color:#1c1c22;overflow:hidden;transform:rotate(-1.5deg);box-shadow:0 40px 80px rgba(0,0,0,.45)">
 <div data-team="{W['side']}" style="height:130px;background:{W['main']};color:{W['ink']};display:flex;align-items:center;padding:0 46px">
  <span style="font-family:Plex;font-size:44px;letter-spacing:6px">ADMIT ONE · 終場</span></div>
 <div style="padding:34px 46px">
  <div class="sans nw" style="font-size:{R.fit(g['head'], 80, 870)}px;font-weight:900">{g['head']}</div>
  <div style="display:grid;grid-template-columns:1fr auto;margin-top:30px;align-items:center">
   <span data-team="{W['side']}" class="sans nw" style="font-size:112px;font-weight:900;color:{on_light(W['main'])}">{W['short']}</span><span data-team="{W['side']}" style="font-family:Bebas;font-size:230px;line-height:.85;color:{on_light(W['main'])};display:inline-block" data-a="count:.9:1.1|glow:0:0" data-gc="{W['main']}" data-gs=".1">{W['score']}</span>
   <span data-team="{L['side']}" class="sans nw" style="font-size:112px;font-weight:900;color:{on_light(L['main'])};opacity:.7">{L['short']}</span><span data-team="{L['side']}" style="font-family:Bebas;font-size:230px;line-height:.85;color:{on_light(L['main'])};opacity:.6" data-a="count:.9:1.1">{L['score']}</span></div></div>
 <div style="position:absolute;left:0;right:0;top:770px;border-top:8px dashed #1c1c22;opacity:.5"></div>
 <div style="position:absolute;left:46px;right:46px;top:800px;display:grid;grid-template-columns:1fr 1.6fr;font-family:Plex;font-size:32px;color:#777;row-gap:2px">
  <span>DATE</span><span>{'MVP' if g['star'] else ''}</span>
  <span class="sans" style="font-size:50px;color:#1c1c22;font-weight:900">{g['md']}</span>
  {f"""<span data-team="{g['star']['side']}" data-a="pop:2.0:.45" class="sans nw" style="display:inline-block;transform-origin:left center;font-size:50px;color:{on_light(star_team(g)['main'])};font-weight:900">{g['star']['name']} {g['star']['pts']}分</span>""" if g['star'] else '<span></span>'}</div>
 <div style="position:absolute;left:46px;right:46px;bottom:36px;height:90px;background:repeating-linear-gradient(90deg,#1c1c22 0 5px,transparent 5px 9px,#1c1c22 9px 11px,transparent 11px 18px)"></div>
</div>
{league_bar(g)}</div>"""


# ---------------------------------------------------------------- 08 Risograph
def riso(g):
    W, L = g["W"], g["L"]
    c1, c2 = W["main"], L["main"]
    grain = "background-image:radial-gradient(rgba(0,0,0,.2) 1px,transparent 1.3px);background-size:5px 5px"
    return f"""<div class="slide" style="background:#f7f1e3;color:#1a1a1a">
<div data-team="{W['side']}" style="position:absolute;left:-80px;top:90px;width:660px;height:660px;border-radius:50%;background:{c1};mix-blend-mode:multiply;opacity:.92"></div>
<div data-team="{L['side']}" style="position:absolute;right:-100px;top:330px;width:580px;height:580px;background:{c2};mix-blend-mode:multiply;opacity:.8;transform:rotate(12deg)"></div>
<div class="bg" style="{grain};opacity:.7"></div>
<div style="position:absolute;left:52px;top:110px;font-family:Bungee;font-size:{330 if len(str(W['score'])) < 3 else 250}px;line-height:.85;color:#1a1a1a;mix-blend-mode:multiply">{W['score']}</div>
<div data-team="{W['side']}" style="position:absolute;left:60px;top:116px;font-family:Bungee;font-size:{330 if len(str(W['score'])) < 3 else 250}px;line-height:.85;color:{c1};mix-blend-mode:multiply;opacity:.55">{W['score']}</div>
<div data-team="{W['side']}" class="sans nw" style="position:absolute;left:52px;top:430px;font-size:120px;font-weight:900;color:#1a1a1a">{W['short']}</div>
<div style="position:absolute;right:52px;top:600px;font-family:Bungee;font-size:200px;line-height:.85;color:#1a1a1a;mix-blend-mode:multiply;opacity:.75;text-align:right">{L['score']}</div>
<div class="sans nw" style="position:absolute;right:52px;top:790px;font-size:100px;font-weight:900;mix-blend-mode:multiply;opacity:.8">{L['short']}</div>
<div style="position:absolute;left:44px;right:44px;top:950px;background:#1a1a1a;color:#f7f1e3;padding:20px 26px">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 80, 940)}px;font-weight:900">{g['head']}</div>
 <div class="sans nw" style="font-size:{max(38, R.fit(g['sub'], 42, 940))}px;margin-top:8px;color:#d8d2c4">{g['sub']}</div></div>
{league_bar(g)}</div>"""


# ---------------------------------------------------------------- 09 Chart as hero
def chart(g):
    a, h = g["away"], g["home"]
    ca, ch = a["acc"], h["acc"]
    per = g["periods"]
    W_, H_ = 984, 420
    if g["volley"]:
        mx = max(abs(p[1] - p[2]) for p in per) or 1
        bw = W_ / len(per)
        svg = f'<line x1="0" x2="{W_}" y1="{H_ / 2}" y2="{H_ / 2}" stroke="#666" stroke-width="3"/>'
        for i, p in enumerate(per):
            m = p[1] - p[2]
            col = ca if m > 0 else ch
            bh = abs(m) / mx * (H_ / 2 - 60)
            y = H_ / 2 - bh if m > 0 else H_ / 2
            svg += (f'<rect x="{i * bw + 24:.0f}" y="{y:.0f}" width="{bw - 48:.0f}" height="{max(bh, 6):.0f}" fill="{col}"/>'
                    f'<text x="{i * bw + bw / 2:.0f}" y="{(y - 14) if m > 0 else (y + bh + 50):.0f}" text-anchor="middle" font-family="Oswald" font-size="46" fill="#fff">{p[1]}-{p[2]}</text>')
        cap = f"每局分差　上：{a['short']}　下：{h['short']}"
    else:
        pts = [0] + [p[3] - p[4] for p in per]
        mx = max(abs(x) for x in pts) or 1
        xs = [i * (W_ - 30) / (len(pts) - 1) + 10 for i in range(len(pts))]
        ys = [H_ / 2 - v / mx * (H_ / 2 - 50) for v in pts]
        path = " ".join(f"{'M' if i == 0 else 'L'}{x:.0f},{y:.0f}" for i, (x, y) in enumerate(zip(xs, ys)))
        area = path + f" L{xs[-1]:.0f},{H_ / 2} L{xs[0]:.0f},{H_ / 2} Z"
        svg = (f'<defs><clipPath id="up"><rect x="0" y="0" width="{W_}" height="{H_ / 2}"/></clipPath>'
               f'<clipPath id="dn"><rect x="0" y="{H_ / 2}" width="{W_}" height="{H_ / 2}"/></clipPath></defs>'
               f'<path d="{area}" fill="{ca}" opacity=".7" clip-path="url(#up)"/><path d="{area}" fill="{ch}" opacity=".7" clip-path="url(#dn)"/>'
               f'<line x1="0" x2="{W_}" y1="{H_ / 2}" y2="{H_ / 2}" stroke="#777" stroke-width="3"/>'
               f'<path d="{path}" fill="none" stroke="#fff" stroke-width="8" stroke-linejoin="round"/>')
        for i, p in enumerate(per):
            svg += f'<circle cx="{xs[i + 1]:.0f}" cy="{ys[i + 1]:.0f}" r="12" fill="#fff"/>'
            svg += f'<text x="{xs[i + 1]:.0f}" y="{ys[i + 1] + (-26 if pts[i + 1] >= 0 else 56):.0f}" text-anchor="middle" font-family="Oswald" font-size="40" fill="#fff">{"+" if pts[i + 1] > 0 else ""}{pts[i + 1]}</text>'
        cap = f"各{g['unit']}結束分差　上方 {a['short']} 領先・下方 {h['short']} 領先"
    return f"""<div class="slide" style="background:#101114">
<div style="position:absolute;left:48px;right:48px;top:60px">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 92, 700)}px;font-weight:900">{g['head']}</div>
 <div class="sans nw" style="font-size:{max(38, R.fit(g['sub'], 42, 700))}px;color:#bbb;margin-top:10px">{g['sub']}</div></div>
<div style="position:absolute;left:48px;right:48px;top:280px;display:flex;justify-content:space-between;align-items:center">
 <div data-team="away" style="display:flex;align-items:center;gap:20px"><span style="width:24px;height:130px;background:{a['main']}"></span><div>
  <div class="sans nw" style="font-size:96px;font-weight:900;color:{ca};line-height:1">{a['short']}</div>
  <div style="font-family:Oswald;font-size:150px;line-height:1;opacity:{1 if g['win'] == 'away' else .5}">{a['score']}</div></div></div>
 <div data-team="home" style="display:flex;align-items:center;gap:20px;text-align:right"><div>
  <div class="sans nw" style="font-size:96px;font-weight:900;color:{ch};line-height:1">{h['short']}</div>
  <div style="font-family:Oswald;font-size:150px;line-height:1;opacity:{1 if g['win'] == 'home' else .5}">{h['score']}</div></div><span style="width:24px;height:130px;background:{h['main']}"></span></div></div>
<svg style="position:absolute;left:48px;top:640px;overflow:visible" width="{W_}" height="{H_}" viewBox="0 0 {W_} {H_}">{svg}</svg>
<div class="sans nw" style="position:absolute;left:48px;top:1090px;font-size:38px;color:#aaa">{cap}</div>
{league_bar(g)}</div>"""


# ---------------------------------------------------------------- 10 Minimal big type
def minimal(g):
    W, L = g["W"], g["L"]
    big = int(min(500, 930 / ((len(str(W["score"])) + len(str(L["score"])) + 0.6) * 0.46)))
    return f"""<div class="slide" style="background:{W['main']};color:{W['ink']}">
<div data-team="{W['side']}" style="position:absolute;inset:0;background-color:{W['main']}"></div>
<div data-team="{L['side']}" style="position:absolute;right:0;top:22px;width:300px;bottom:{BAR}px;background:{L['main']}"></div>
<div style="position:absolute;left:60px;right:60px;top:130px;font-family:Anton;font-size:{big}px;line-height:.9;letter-spacing:-6px;height:560px;display:flex;align-items:center;justify-content:center;
 text-shadow:0 10px 40px rgba(0,0,0,.25)">{W['score']}<span style="opacity:.4">:</span>{L['score']}</div>
<div style="position:absolute;left:52px;right:52px;top:720px;display:flex;justify-content:space-between" class="sans">
 <span data-team="{W['side']}" class="nw" style="font-size:120px;font-weight:900">{W['short']}</span><span data-team="{L['side']}" class="nw" style="font-size:104px;font-weight:900;color:{L['ink']};opacity:.8">{L['short']}</span></div>
<div style="position:absolute;left:52px;right:340px;top:930px" class="sans">
 <div class="nw" style="font-size:{R.fit(g['head'], 72, 690)}px;font-weight:900">{g['head']}</div>
 <div class="nw" style="font-size:{max(38, R.fit(g['sub'], 42, 690))}px;margin-top:12px;opacity:.85">{g['sub']}</div></div>
{league_bar(g)}</div>"""


# ---------------------------------------------------------------- 11 Trading card
def card(g):
    W, L = g["W"], g["L"]
    foil = "linear-gradient(135deg,#f5d76e,#fff7d1 25%,#c9a227 50%,#fff1a8 75%,#b8901c)"
    ls = line_table(g, cell="font-family:Oswald;font-size:40px;padding:2px 0;color:#444;",
                    head_style="font-family:Oswald;font-size:30px;color:#888",
                    hi=lambda s, w: f"color:{on_light(g[s]['main'])};" if w else "")
    return f"""<div class="slide" style="background:#14161c">
<div class="bg" style="background:radial-gradient(circle at 30% 30%,{W['main']}aa,transparent 55%),radial-gradient(circle at 80% 80%,{L['main']}88,transparent 55%)"></div>
<div style="position:absolute;left:70px;right:70px;top:50px;bottom:{BAR + 40}px;border-radius:30px;padding:16px;background:{foil};box-shadow:0 40px 90px rgba(0,0,0,.6)">
 <div style="position:relative;height:100%;border-radius:18px;background:#fbfaf6;overflow:hidden">
  <div data-team="{W['side']}" style="height:560px;background:{W['main']};position:relative;color:{W['ink']}">
   <div data-team="{L['side']}" style="position:absolute;inset:0;background:{L['main']};clip-path:polygon(0 92.2%,100% 33.2%,100% 100%,0 100%)"></div>
   <div style="position:absolute;left:30px;top:24px;font-family:Oswald;font-size:40px;color:#fff;letter-spacing:4px;background:rgba(0,0,0,.4);padding:4px 16px">GAME CARD · 終場</div>
   <div class="sans nw" style="position:absolute;left:30px;top:120px;font-size:120px;font-weight:900">{W['short']}</div>
   <div class="sans nw" style="position:absolute;left:30px;top:270px;font-size:60px;font-weight:900;opacity:.9">勝 {L['short']}</div>
   <div style="position:absolute;right:30px;top:100px;font-family:Anton;font-size:{240 if len(str(W['score'])) < 3 else 200}px;line-height:.9;color:#fff;text-shadow:6px 6px 0 rgba(0,0,0,.3)">{W['score']}</div>
   <div style="position:absolute;right:36px;bottom:24px;font-family:Anton;font-size:130px;line-height:.9;color:#fff;opacity:.85">{L['score']}</div></div>
  <div style="padding:20px 30px;color:#111">
   <div class="sans nw" style="font-size:{R.fit(g['head'], 60, 820)}px;font-weight:900">{g['head']}</div>
   <div style="display:flex;justify-content:space-between;align-items:center;margin-top:10px;border-top:4px solid #111;padding-top:8px">
    {card_star(g)}</div>
   <div class="sans" style="font-size:40px">{ls}</div></div></div></div>
{league_bar(g)}</div>"""


def card_star(g):
    if not g["star"]:
        return ""
    t = star_team(g)
    c = on_light(t["main"])
    return f"""<div data-team="{t['side']}" class="sans" style="font-size:56px;font-weight:900;color:{c}">★ {g['star']['name']}<span style="font-size:34px"> {t['short']}</span></div>
    <div data-team="{t['side']}" style="font-family:Anton;font-size:100px;color:{c}">{g['star']['pts']}<span class="sans" style="font-size:40px"> 分</span></div>"""


# ---------------------------------------------------------------- 12 Constructivist
def construct(g):
    W, L = g["W"], g["L"]
    return f"""<div class="slide" style="background:#ebe3d0;color:#111">
<div data-team="{W['side']}" style="position:absolute;left:-200px;top:560px;width:1600px;height:230px;background:{W['main']};transform:rotate(-24deg)"></div>
<div data-team="{L['side']}" style="position:absolute;left:-200px;top:800px;width:1600px;height:120px;background:{L['main']};transform:rotate(-24deg)"></div>
<div data-team="{W['side']}" style="position:absolute;right:56px;top:90px;width:400px;height:400px;border-radius:50%;background:#111;display:flex;align-items:center;justify-content:center;
 font-family:Oswald;font-size:{200 if len(str(W['score'])) < 3 else 170}px;color:{W['acc']}">{W['score']}</div>
<div class="sans" style="position:absolute;left:48px;top:90px;font-size:52px;font-weight:900;background:#111;color:#ebe3d0;padding:4px 20px;letter-spacing:6px">終場</div>
<div class="sans nw" style="position:absolute;left:48px;top:190px;font-size:{R.fit(W['short'], 150, 540)}px;font-weight:900;line-height:1">{W['short']}</div>
<div data-team="{W['side']}" class="sans" style="position:absolute;left:48px;top:360px;font-size:60px;font-weight:900;color:{on_light(W['main'])}">勝 ▶</div>
<div data-team="{L['side']}" style="position:absolute;left:500px;top:730px;transform:rotate(-24deg);transform-origin:left top;white-space:nowrap;color:{L['ink']}">
 <span class="sans" style="font-weight:900;font-size:96px">{L['short']}</span> <span style="font-family:Oswald;font-size:120px">{L['score']}</span></div>
<div style="position:absolute;left:30px;right:30px;top:960px;background:#ebe3d0;padding:16px 22px;border-left:20px solid #111">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 82, 940)}px;font-weight:900">{g['head']}</div>
 <div class="sans nw" style="font-size:{max(38, R.fit(g['sub'], 42, 940))}px;margin-top:8px;color:#333">{g['sub']}</div></div>
{league_bar(g)}</div>"""


# ---------------------------------------------------------------- 13 Halftone comic
def comic(g):
    W, L = g["W"], g["L"]
    dots = f"background-image:radial-gradient({L['main']} 30%,transparent 32%);background-size:26px 26px"
    burst = "polygon(50% 0%,61% 26%,90% 10%,76% 38%,100% 50%,76% 62%,90% 90%,61% 74%,50% 100%,39% 74%,10% 90%,24% 62%,0% 50%,24% 38%,10% 10%,39% 26%)"
    return f"""<div class="slide" style="background:#fff;color:#111">
<div class="bg" style="{dots};opacity:.3"></div>
<div style="position:absolute;left:20px;top:150px;width:720px;height:720px;background:#111;clip-path:{burst}"></div>
<div data-team="{W['side']}" style="position:absolute;left:36px;top:166px;width:688px;height:688px;background:{W['main']};clip-path:{burst}"></div>
<div style="position:absolute;left:20px;top:150px;width:720px;height:720px;display:flex;flex-direction:column;align-items:center;justify-content:center;color:{W['ink']}">
 <div class="sans nw" style="font-size:{R.fit(W['short'], 120, 400)}px;font-weight:900">{W['short']}</div>
 <div style="font-family:Bungee;font-size:{210 if len(str(W['score'])) < 3 else 160}px;line-height:.9;-webkit-text-stroke:5px #111;color:#fff">{W['score']}</div></div>
<div data-team="{L['side']}" style="position:absolute;right:48px;top:640px;background:{L['main']};color:{L['ink']};border:6px solid #111;border-radius:24px;padding:14px 26px;transform:rotate(4deg);box-shadow:10px 10px 0 #111;text-align:center">
 <div class="sans nw" style="font-size:84px;font-weight:900">{L['short']}</div>
 <div style="font-family:Bungee;font-size:110px;line-height:1">{L['score']}</div></div>
<div style="position:absolute;left:40px;top:60px;background:#111;color:#fff;font-family:Bungee;font-size:56px;padding:6px 24px;transform:rotate(-3deg)">FINAL! 終場</div>
<div style="position:absolute;left:40px;right:56px;top:940px;background:#fff;border:6px solid #111;border-left:26px solid {W['main']};padding:16px 24px;box-shadow:10px 10px 0 #111">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 80, 900)}px;font-weight:900">{g['head']}</div>
 <div class="sans nw" style="font-size:{max(38, R.fit(g['sub'], 42, 900))}px;margin-top:6px">{g['sub']}</div></div>
{league_bar(g)}</div>"""


# ---------------------------------------------------------------- 14 Retro 90s
def retro(g):
    W, L = g["W"], g["L"]
    stripes = f"background:linear-gradient(180deg,{W['acc']} 0 22%,{W['main']} 22% 50%,{L['acc']} 50% 72%,{L['main']} 72%)"
    return f"""<div class="slide" style="background:#111">
<div data-a="wipe:0:.7" style="position:absolute;left:-100px;right:-100px;top:650px;height:280px;{stripes};transform:skewY(-8deg)"></div>
<div style="position:absolute;left:96px;right:96px;top:110px;display:flex;align-items:center;gap:110px">
 <div data-team="{W['side']}" data-a="slam:.45:.45|glow:0:0" data-gc="{W['acc']}" data-gs=".45" style="flex:none;font-family:Anton;font-style:italic;font-size:{360 if len(str(W['score'])) < 3 else 280}px;line-height:.85;color:#fff;transform:skewX(-10deg);
 text-shadow:10px 10px 0 {W['main']},20px 20px 0 {W['acc']}"><span data-a="count:.45:.9">{W['score']}</span></div>
 <div style="min-width:0">
  <div data-team="{W['side']}" data-a="slideR:.85:.5" class="sans nw" style="font-size:{R.fit(W['short'], 124, 520 if len(str(W['score'])) < 2 else 400 if len(str(W['score'])) < 3 else 300)}px;font-weight:900;color:#fff;transform:skewX(-10deg);text-shadow:6px 6px 0 {W['main']}">{W['short']}</div>
  <div data-team="{L['side']}" data-a="fadeUp:1.2:.5" class="sans nw" style="margin-top:18px;font-size:64px;font-weight:900;color:{L['acc']};transform:skewX(-10deg)">vs {L['short']} <span data-a="count:1.2:.8" style="font-family:Anton;font-size:96px">{L['score']}</span></div>
 </div></div>
<div data-a="fadeUp:1.6:.6" style="position:absolute;left:52px;right:52px;top:990px;transform:skewX(-6deg)">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 84, 960)}px;font-weight:900;color:#fff">{g['head']}</div>
 <div class="sans nw" style="font-size:{max(38, R.fit(g['sub'], 42, 960))}px;margin-top:10px;color:#ddd">{g['sub']}</div></div>
{league_bar(g)}</div>"""


NEEDS_STAR = {"brutal"}     # designs whose layout is built around a top player box
STYLES = [("led", None), ("swiss", None), ("newspaper", None), ("sportspaper", None), ("brutal", None), ("broadcast", None),
          ("ticket", None), ("riso", None), ("chart", None), ("minimal", None), ("card", None), ("construct", None),
          ("comic", None), ("retro", None)]
SHIFT = 60         # the bottom bar is gone: content placed at top >= SHIFT_FROM moves down this much


def _shifted(fn):
    """Move a cover's content down into the space the old bottom bar used (and away from the league
    tab at the top). Only absolutely placed boxes whose top is at least SHIFT_FROM move; full-bleed
    backgrounds and top header bands stay where they are."""
    import functools

    @functools.wraps(fn)
    def wrap(g):
        return re.sub(r"(position:absolute;[^\"]*?\btop:)(\d+)px",
                      lambda m: f"{m.group(1)}{int(m.group(2)) + SHIFT if int(m.group(2)) >= SHIFT_FROM else int(m.group(2))}px",
                      fn(g))
    return wrap


SHIFT_FROM = 100
NO_SHIFT = {"swiss", "ticket"}   # their parts interlock; they keep their own placement
STYLES = [(k, globals()[k] if k in NO_SHIFT else _shifted(globals()[k])) for k, _ in STYLES]
import designs2  # noqa: E402  covers 15-30, laid out for the full canvas (no shift)
STYLES += designs2.NEW_STYLES


def _patterned(fn):
    """Give every block filled with a team's colour that team's texture (render.TEAM_PATTERN), so teams
    differ by more than colour. Only data-team elements whose own background is the team's field
    colour are touched (not text, not gradients)."""
    import functools

    @functools.wraps(fn)
    def wrap(g):
        def add(m):
            side, style = m.group(1), m.group(2)
            main = g[side]["main"].lower()
            if re.search(r"background:\s*" + re.escape(main) + r"\s*(;|$)", style.lower()) and "background-image" not in style:
                style = style.rstrip(";") + ";" + R.team_pattern(g[side].get("key"))
            return f'data-team="{side}" style="{style}"'
        return re.sub(r'data-team="(away|home)" style="([^"]*)"', add, fn(g))
    return wrap


STYLES = [(k, _patterned(f)) for k, f in STYLES]
DESIGNS = [("01 LED 計分板", led), ("02 瑞士國際主義", swiss), ("03 報紙頭版", newspaper), ("04 日式體育報", sportspaper),
           ("05 新野獸派", brutal), ("06 轉播比分條", broadcast), ("07 球票票根", ticket), ("08 孔版印刷 Riso", riso),
           ("09 圖表主角", chart), ("10 極簡大字", minimal), ("11 球員卡", card), ("12 構成主義", construct),
           ("13 美漫網點", comic), ("14 90 年代復古", retro)]


def shoot(items, out_dir):
    from playwright.sync_api import sync_playwright
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1080, "height": 1350})
        for name, html in items:
            pg.set_content(f"<!DOCTYPE html><html><head><meta charset=utf-8><style>{CSS}</style></head><body>{html}</body></html>")
            pg.wait_for_timeout(120)
            p = os.path.join(out_dir, name + ".png")
            pg.screenshot(path=p)
            paths.append(p)
        b.close()
    return paths


if __name__ == "__main__":
    data, plan, out = sys.argv[1:4]
    g = game(data, plan)
    tag = pathlib.Path(data).parent.name
    print("\n".join(shoot([(f"{n.split()[0]}_{tag}", f(g)) for n, f in DESIGNS], out)))
