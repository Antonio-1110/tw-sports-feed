"""
Design exploration: the same game rendered as cover in many distinct styles.
No logos or photos: type, colour, geometry and data only.

    python designs.py <data.json> <plan.json> <out_dir>
"""
from __future__ import annotations

import json
import os
import pathlib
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
LEAGUE_NAME = {"tpbl": "TPBL", "plg": "PLG", "tpvl": "TPVL", "tvl-men": "企業聯賽男子組", "tvl-women": "企業聯賽女子組"}


def game(data_path, plan_path):
    r = json.loads(pathlib.Path(data_path).read_text(encoding="utf-8"))
    plan = json.loads(pathlib.Path(plan_path).read_text(encoding="utf-8"))
    lg = r.get("league") or "tpbl"
    volley = r.get("sport") == "volleyball"
    win = "away" if r["away_score"] > r["home_score"] else "home"
    lose = "home" if win == "away" else "away"

    def team(s):
        name, main, acc = R.short(r, s)
        return {"short": name, "name": r[s]["name"], "main": main, "acc": acc, "score": r[s + "_score"], "ink": R._ink(main)}

    box = [(s, p) for s in ("away", "home") for p in r.get("box", {}).get(s, [])]
    key = "points" if volley else "pts"
    s_, p = max(box, key=lambda x: x[1].get(key) or 0) if box else (win, {"name": "", key: 0})
    if volley:
        line = f"{p.get('points', 0)} 分（攻擊 {p.get('attack', 0)}、攔網 {p.get('block', 0)}、發球 {p.get('ace', 0)}）"
    else:
        line = f"{p.get('pts', 0)} 分 {p.get('reb', 0)} 籃板 {p.get('ast', 0)} 助攻"
    d = r["date"]
    return {
        "league": lg, "badge": LEAGUE_NAME.get(lg, lg.upper()), "volley": volley,
        "date": d.replace("-", "."), "md": f"{int(d[5:7])}/{int(d[8:10])}", "weekday": r.get("weekday", ""),
        "venue": r.get("venue") or "", "att": r.get("attendance"),
        "head": plan["cover"][0], "sub": plan["cover"][1].replace("　", " ・ "),
        "away": team("away"), "home": team("home"), "W": team(win), "L": team(lose), "win": win,
        "periods": [(p_["label"], p_["away_pts"], p_["home_pts"], p_["away_total"], p_["home_total"]) for p_ in r["periods"]],
        "star": {"name": p.get("name", ""), "team": R.short(r, s_)[0], "line": line, "pts": p.get(key, 0)},
        "unit": "局" if volley else "節",
    }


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
        rows += f"<tr><td style='text-align:left;{cell}'>{t['short']}</td>{cells}<td style='{cell}font-weight:900'>{t['score']}</td></tr>"
    return f"<table class='{cls}' style='width:100%;border-collapse:collapse;text-align:center;color:inherit;font-size:inherit'><tr><td></td>{heads}<td style='{head_style}'>T</td></tr>{rows}</table>"


def foot_text(g):
    att = f" ・ 觀眾 {g['att']:,} 人" if g.get("att") else ""
    return f"{g['venue']}{att}"


# ---------------------------------------------------------------- 01 LED scoreboard
def led(g):
    dots = "background-image:radial-gradient(circle,rgba(0,0,0,0) 0 2.2px,#050505 2.6px);background-size:7px 7px"
    amber, red = "#ffb020", "#ff3b2f"

    def digits(n, col):
        return f"""<div style="position:relative;display:inline-block;font-family:VT323;font-size:300px;line-height:.78;color:{col};
 text-shadow:0 0 18px {col}aa,0 0 40px {col}55">{n}<div style="position:absolute;inset:0;{dots}"></div></div>"""
    rows = ""
    for s in ("away", "home"):
        t = g[s]
        won = s == g["win"]
        rows += f"""<div style="display:flex;align-items:center;justify-content:space-between;padding:22px 40px;border-bottom:4px solid #1d1d1d">
 <div style="display:flex;align-items:center;gap:26px"><div style="width:26px;height:110px;background:{t['main']};box-shadow:0 0 22px {t['main']}"></div>
  <div class="sans nw" style="font-size:96px;font-weight:900;color:{'#fff' if won else '#777'}">{t['short']}</div></div>
 {digits(t['score'], amber if won else '#6b4a10')}</div>"""
    ls = line_table(g, cell="font-family:VT323;font-size:56px;color:#ffb020;padding:4px 0;",
                    head_style="font-family:VT323;font-size:40px;color:#7a7a7a",
                    hi=lambda s, w: "" if w else "color:#6b4a10;")
    return f"""<div class="slide" style="background:#0b0b0b">
<div class="bg" style="background:radial-gradient(ellipse at 50% 0%,#2a2a2a,#0b0b0b 60%)"></div>
<div style="position:absolute;left:56px;right:56px;top:120px;display:flex;justify-content:space-between;align-items:center">
 <div style="font-family:VT323;font-size:58px;color:{red};letter-spacing:6px;text-shadow:0 0 16px {red}">● FINAL</div>
 <div style="font-family:VT323;font-size:46px;color:#9a9a9a">{g['date']} {g['badge']}</div></div>
<div style="position:absolute;left:56px;right:56px;top:210px;background:#141414;border:6px solid #2b2b2b;border-radius:18px;
 box-shadow:inset 0 0 60px #000">{rows}<div style="padding:18px 40px 26px">{ls}</div></div>
<div style="position:absolute;left:56px;right:56px;top:1050px">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 84, 968)}px;font-weight:900">{g['head']}</div>
 <div class="sans nw" style="font-size:{R.fit(g['sub'], 34, 968)}px;color:#bdbdbd;margin-top:12px">{g['sub']}</div></div>
<div style="position:absolute;left:56px;right:56px;bottom:56px;display:flex;justify-content:space-between;font-family:VT323;font-size:34px;color:#777">
 <span class="sans" style="font-size:24px">{foot_text(g)}</span><span>@PRO_SPORT.TAIWAN  ►</span></div></div>"""


# ---------------------------------------------------------------- 02 Swiss
def swiss(g):
    red = "#e3241b"
    W, L = g["W"], g["L"]
    nd = max(len(str(W["score"])), len(str(L["score"])))
    big = 400 if nd < 3 else 290
    per = "".join(f"""<div style="flex:1;border-left:3px solid #111;padding-left:14px">
<div style="font-family:Grotesk;font-size:26px;color:#777">{p[0]}</div>
<div style="font-family:Grotesk;font-size:52px;font-weight:700;line-height:1.1">{p[1]}<br><span style="color:#999">{p[2]}</span></div></div>""" for p in g["periods"])
    return f"""<div class="slide" style="background:#f4f3ef;color:#111">
<div style="position:absolute;left:64px;right:64px;top:64px;display:grid;grid-template-columns:1fr 1fr;font-family:Grotesk;font-size:28px">
 <div>Final / 終場</div><div style="text-align:right">{g['badge']}　{g['date']}</div></div>
<div style="position:absolute;left:64px;right:64px;top:120px;border-top:10px solid #111"></div>
<div style="position:absolute;left:64px;top:160px;font-family:Grotesk;font-weight:700;font-size:{big}px;line-height:.8;letter-spacing:-14px;color:{red}">{W['score']}</div>
<div style="position:absolute;left:64px;top:500px;font-family:Grotesk;font-weight:700;font-size:{big}px;line-height:.8;letter-spacing:-14px;color:#111">{L['score']}</div>
<div style="position:absolute;left:640px;right:64px;top:176px">
 <div class="sans" style="font-size:30px;color:#777">勝</div><div class="sans nw" style="font-size:96px;font-weight:900;line-height:1.05">{W['short']}</div></div>
<div style="position:absolute;left:640px;right:64px;top:516px">
 <div class="sans" style="font-size:30px;color:#777">負</div><div class="sans nw" style="font-size:96px;font-weight:900;line-height:1.05;color:#555">{L['short']}</div></div>
<div style="position:absolute;left:64px;right:64px;top:850px;border-top:3px solid #111;padding-top:24px">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 76)}px;font-weight:900">{g['head']}</div>
 <div class="sans nw" style="font-size:{R.fit(g['sub'], 30)}px;color:#444;margin-top:10px">{g['sub']}</div></div>
<div style="position:absolute;left:64px;right:64px;top:1080px;display:flex;gap:0">{per}</div>
<div style="position:absolute;left:64px;right:64px;bottom:48px;display:flex;justify-content:space-between;font-family:Grotesk;font-size:22px;color:#555">
 <span class="sans">{foot_text(g)}</span><span>@pro_sport.taiwan →</span></div></div>"""


# ---------------------------------------------------------------- 03 Newspaper front page
def newspaper(g):
    W, L = g["W"], g["L"]
    ls = line_table(g, cell="font-family:Playfair;font-size:30px;padding:6px 0;border-bottom:1px solid #bbb;",
                    head_style="font-family:Playfair;font-size:22px;color:#666;border-bottom:2px solid #111")
    return f"""<div class="slide" style="background:#efe9dc;color:#161412">
<div class="bg" style="background:radial-gradient(ellipse at 30% 20%,rgba(255,255,255,.5),transparent 60%)"></div>
<div style="position:absolute;left:56px;right:56px;top:56px;text-align:center;border-bottom:3px double #161412;padding-bottom:10px">
 <div class="serif" style="font-size:96px;font-weight:900;letter-spacing:20px">球場日報</div>
 <div style="display:flex;justify-content:space-between;font-family:Playfair;font-size:24px;margin-top:4px">
  <span>{g['badge']} EDITION</span><span class="serif">{g['date']} {g['weekday']}</span><span>@pro_sport.taiwan</span></div></div>
<div style="position:absolute;left:56px;right:56px;top:270px">
 <div class="serif nw" style="font-size:{R.fit(g['head'], 116, 968)}px;font-weight:900;line-height:1.1">{g['head']}</div>
 <div class="serif nw" style="font-size:{R.fit(g['sub'], 34, 968)}px;margin-top:14px;color:#3a3530;border-bottom:1px solid #161412;padding-bottom:18px">{g['sub']}</div></div>
<div style="position:absolute;left:56px;right:56px;top:500px;display:grid;grid-template-columns:1.25fr 1fr;gap:40px">
 <div style="border-right:1px solid #161412;padding-right:36px">
  <div style="font-family:Playfair;font-size:26px;letter-spacing:4px">FINAL SCORE</div>
  <div style="display:flex;align-items:baseline;justify-content:space-between;margin-top:8px">
   <span class="serif nw" style="font-size:80px;font-weight:900">{W['short']}</span><span style="font-family:Playfair;font-size:170px;line-height:1">{W['score']}</span></div>
  <div style="display:flex;align-items:baseline;justify-content:space-between;color:#6b645c">
   <span class="serif nw" style="font-size:80px;font-weight:900">{L['short']}</span><span style="font-family:Playfair;font-size:170px;line-height:1">{L['score']}</span></div></div>
 <div>
  <div class="serif" style="font-size:26px;border-bottom:2px solid #161412;padding-bottom:6px">本場焦點</div>
  <div class="serif nw" style="font-size:58px;font-weight:900;margin-top:16px">{g['star']['name']}</div>
  <div class="serif" style="font-size:30px;margin-top:6px;line-height:1.5">{g['star']['team']}　{g['star']['line']}</div>
  <div class="serif" style="font-size:24px;color:#6b645c;margin-top:22px;line-height:1.6">{foot_text(g)}</div></div></div>
<div style="position:absolute;left:56px;right:56px;top:1000px">{ls}</div>
<div style="position:absolute;left:56px;right:56px;bottom:44px;border-top:3px double #161412;padding-top:10px;display:flex;justify-content:space-between;font-family:Playfair;font-size:22px">
 <span class="serif">逐{g['unit']}分析與數據 見下頁</span><span>CONTINUED ON P.2 →</span></div></div>"""


# ---------------------------------------------------------------- 04 Japanese sports paper
def sportspaper(g):
    W, L = g["W"], g["L"]
    vert = W["short"] + "勝"
    return f"""<div class="slide" style="background:#fffdf6;color:#111">
<div style="position:absolute;left:0;right:0;top:0;height:150px;background:#d7001f;display:flex;align-items:center;padding:0 56px;justify-content:space-between">
 <div class="sans" style="font-size:64px;font-weight:900;color:#fff;letter-spacing:6px">{g['badge']}速報</div>
 <div style="font-family:Oswald;font-size:40px;color:#ffe600">{g['date']}</div></div>
<div style="position:absolute;right:56px;top:190px;writing-mode:vertical-rl;font-size:{min(210, 1000 // len(vert))}px;font-weight:900;line-height:1;
 color:#111;-webkit-text-stroke:2px #111;text-shadow:10px 10px 0 #ffe600">{vert}</div>
<div style="position:absolute;left:56px;top:200px;width:640px">
 <div style="display:inline-block;background:#111;color:#ffe600;font-size:44px;font-weight:900;padding:6px 20px">終場</div>
 <div style="display:flex;align-items:baseline;gap:20px;margin-top:20px">
  <span style="font-family:Oswald;font-size:{290 if len(str(W['score'])) < 3 else 210}px;line-height:.85;color:#d7001f">{W['score']}</span>
  <span style="font-family:Oswald;font-size:100px;color:#111">-</span>
  <span style="font-family:Oswald;font-size:{200 if len(str(L['score'])) < 3 else 140}px;line-height:.85;color:#111">{L['score']}</span></div>
 <div class="nw" style="font-size:48px;font-weight:900;margin-top:16px">{W['short']} <span style="color:#d7001f">○</span>　{L['short']} <span>●</span></div></div>
<div style="position:absolute;left:56px;top:660px;width:740px;background:#111;color:#fff;padding:24px 28px;transform:rotate(-2deg)">
 <div class="nw" style="font-size:{R.fit(g['head'], 76, 690)}px;font-weight:900;line-height:1.15">{g['head']}</div></div>
<div style="position:absolute;left:56px;top:860px;width:740px;border-left:16px solid #ffe600;padding-left:22px">
 <div style="font-size:30px;color:#d7001f;font-weight:900">殊勳</div>
 <div class="nw" style="font-size:72px;font-weight:900;line-height:1.1">{g['star']['name']}</div>
 <div style="font-size:32px;margin-top:6px">{g['star']['line']}</div></div>
<div style="position:absolute;left:56px;width:740px;top:1110px;font-size:{R.fit(g['sub'], 30, 740)}px;line-height:1.5;color:#333" class="nw">{g['sub']}</div>
<div style="position:absolute;left:0;right:0;bottom:0;height:90px;background:#111;color:#fff;display:flex;align-items:center;justify-content:space-between;padding:0 56px;font-size:24px">
 <span>{foot_text(g)}</span><span style="font-family:Oswald;font-size:30px;color:#ffe600">@pro_sport.taiwan ▶</span></div></div>"""


# ---------------------------------------------------------------- 05 Neo-brutalist
def brutal(g):
    W, L = g["W"], g["L"]
    lime = "#c6ff3d"
    box = "border:6px solid #111;box-shadow:14px 14px 0 #111"
    return f"""<div class="slide" style="background:#f1efe8;color:#111">
<div style="position:absolute;left:52px;top:56px;{box};background:{lime};padding:8px 22px;font-family:Archivo;font-size:40px">FINAL</div>
<div style="position:absolute;right:66px;top:56px;{box};background:#fff;padding:10px 22px;font-family:Archivo;font-size:32px">{g['badge']} · {g['md']}</div>
<div style="position:absolute;left:52px;right:66px;top:200px;{box};background:#fff;padding:24px 30px">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 88, 900)}px;font-weight:900;line-height:1.1">{g['head']}</div></div>
<div style="position:absolute;left:52px;width:600px;top:420px;{box};background:{W['main']};color:{W['ink']};height:330px;padding:20px 30px">
 <div class="sans nw" style="font-size:80px;font-weight:900">{W['short']}</div>
 <div style="font-family:Archivo;font-size:200px;line-height:.9;position:absolute;right:30px;bottom:10px">{W['score']}</div></div>
<div style="position:absolute;left:52px;width:600px;top:790px;{box};background:#fff;height:250px;padding:20px 30px;color:#555">
 <div class="sans nw" style="font-size:64px;font-weight:900">{L['short']}</div>
 <div style="font-family:Archivo;font-size:150px;line-height:.9;position:absolute;right:30px;bottom:10px">{L['score']}</div></div>
<div style="position:absolute;left:700px;right:66px;top:420px;{box};background:#111;color:#fff;height:620px;padding:26px">
 <div style="font-family:Archivo;font-size:28px;color:{lime}">MVP</div>
 <div class="sans" style="font-size:58px;font-weight:900;line-height:1.1;margin-top:10px">{g['star']['name']}</div>
 <div style="font-family:Archivo;font-size:150px;color:{lime};line-height:1;margin-top:20px">{g['star']['pts']}</div>
 <div class="sans" style="font-size:30px">分</div>
 <div class="sans" style="font-size:24px;color:#bbb;margin-top:30px;line-height:1.5">{g['star']['line']}</div></div>
<div style="position:absolute;left:52px;right:66px;top:1090px;font-size:{R.fit(g['sub'], 30, 960)}px" class="sans nw">{g['sub']}</div>
<div style="position:absolute;left:52px;right:66px;bottom:52px;display:flex;justify-content:space-between;font-family:Archivo;font-size:24px">
 <span class="sans">{foot_text(g)}</span><span>SWIPE →</span></div></div>"""


# ---------------------------------------------------------------- 06 Broadcast lower third
def broadcast(g):
    a, h = g["away"], g["home"]
    bar = lambda t, al: f"""<div style="flex:1;display:flex;align-items:center;justify-content:{al};gap:24px;background:linear-gradient(180deg,{t['main']},{R._lighten(t['main'], -0.0) if False else t['main']}cc);
 padding:0 34px;height:150px;color:{t['ink']}"><span class="sans nw" style="font-size:72px;font-weight:900">{t['short']}</span></div>"""  # noqa: E731
    return f"""<div class="slide" style="background:#05070d">
<div class="bg" style="background:radial-gradient(ellipse at 50% 35%,#24324f 0,#05070d 65%)"></div>
<div class="bg" style="background:repeating-linear-gradient(0deg,rgba(255,255,255,.03) 0 2px,transparent 2px 6px)"></div>
<div style="position:absolute;left:0;right:0;top:250px;text-align:center;font-family:Oswald;font-size:46px;letter-spacing:14px;color:#9fb3d9">{g['badge']}  ·  FINAL</div>
<div style="position:absolute;left:60px;right:60px;top:330px;display:flex;align-items:stretch;box-shadow:0 30px 80px rgba(0,0,0,.6)">
 {bar(a, 'flex-start')}
 <div style="display:flex;align-items:center;gap:22px;background:#0d1220;padding:0 30px;font-family:Oswald;font-size:120px;color:#fff;border-top:6px solid #fff">
  <span style="opacity:{1 if g['win'] == 'away' else .5}">{a['score']}</span><span style="font-size:60px;opacity:.4">–</span><span style="opacity:{1 if g['win'] == 'home' else .5}">{h['score']}</span></div>
 {bar(h, 'flex-end')}</div>
<div style="position:absolute;left:60px;right:60px;top:480px;display:flex;justify-content:center">
 <div style="background:#fff;color:#05070d;font-family:Oswald;font-size:34px;letter-spacing:8px;padding:6px 30px">FINAL / 終場</div></div>
<div style="position:absolute;left:60px;right:60px;top:600px;text-align:center">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 84, 960)}px;font-weight:900">{g['head']}</div>
 <div class="sans nw" style="font-size:{R.fit(g['sub'], 32, 960)}px;color:#b8c4dc;margin-top:12px">{g['sub']}</div></div>
<div style="position:absolute;left:60px;right:60px;top:840px">
 {line_table(g, cell="font-family:Oswald;font-size:40px;color:#fff;padding:10px 0;background:rgba(255,255,255,.05);border-bottom:2px solid #05070d;",
             head_style="font-family:Oswald;font-size:28px;color:#9fb3d9;padding-bottom:8px", hi=lambda s, w: "" if w else "color:#7a88a6;")}</div>
<div style="position:absolute;left:0;right:0;bottom:0;height:80px;background:#e10600;display:flex;align-items:center;justify-content:space-between;padding:0 60px">
 <span class="sans" style="font-size:24px">{foot_text(g)}</span><span style="font-family:Oswald;font-size:30px;letter-spacing:3px">@PRO_SPORT.TAIWAN ›</span></div></div>"""


# ---------------------------------------------------------------- 07 Ticket stub
def ticket(g):
    W, L = g["W"], g["L"]
    perf = "background:radial-gradient(circle at 50% 50%,#1c1c22 0 12px,transparent 13px) 0 0/40px 40px repeat-y"
    return f"""<div class="slide" style="background:#1c1c22">
<div class="bg" style="background:repeating-linear-gradient(135deg,rgba(255,255,255,.03) 0 20px,transparent 20px 40px)"></div>
<div style="position:absolute;left:70px;right:70px;top:150px;height:1050px;background:#f6efe0;border-radius:26px;color:#1c1c22;overflow:hidden;transform:rotate(-1.5deg);box-shadow:0 40px 80px rgba(0,0,0,.5)">
 <div style="height:120px;background:{W['main']};color:{W['ink']};display:flex;align-items:center;justify-content:space-between;padding:0 50px">
  <span style="font-family:Plex;font-size:34px;letter-spacing:6px">ADMIT ONE · FINAL</span><span style="font-family:Plex;font-size:30px">{g['badge']}</span></div>
 <div style="padding:40px 50px">
  <div style="font-family:Plex;font-size:26px;color:#777">MATCH / 賽事</div>
  <div class="sans nw" style="font-size:{R.fit(g['head'], 78, 840)}px;font-weight:900;margin-top:6px">{g['head']}</div>
  <div style="display:grid;grid-template-columns:1fr auto;row-gap:6px;margin-top:40px;align-items:baseline">
   <span class="sans nw" style="font-size:90px;font-weight:900">{W['short']}</span><span style="font-family:Bebas;font-size:200px;line-height:.85;color:{W['main']}">{W['score']}</span>
   <span class="sans nw" style="font-size:90px;font-weight:900;color:#8a8478">{L['short']}</span><span style="font-family:Bebas;font-size:200px;line-height:.85;color:#8a8478">{L['score']}</span></div>
 </div>
 <div style="position:absolute;left:0;right:0;top:760px;height:26px;{perf.replace('repeat-y', 'repeat-x')}"></div>
 <div style="position:absolute;left:50px;right:50px;top:810px;display:grid;grid-template-columns:repeat(3,1fr);font-family:Plex;font-size:24px;color:#777;row-gap:4px">
  <span>DATE</span><span>VENUE</span><span>MVP</span>
  <span style="font-size:36px;color:#1c1c22">{g['md']}{g['weekday']}</span>
  <span class="sans nw" style="font-size:28px;color:#1c1c22;overflow:hidden">{g['venue'][:8]}</span>
  <span class="sans nw" style="font-size:32px;color:#1c1c22;font-weight:900">{g['star']['name']}</span></div>
 <div style="position:absolute;left:50px;right:50px;bottom:40px;height:70px;background:repeating-linear-gradient(90deg,#1c1c22 0 4px,transparent 4px 7px,#1c1c22 7px 9px,transparent 9px 15px)"></div>
</div>
<div style="position:absolute;left:70px;right:70px;bottom:60px;display:flex;justify-content:space-between;font-family:Plex;font-size:24px;color:#bbb">
 <span class="sans nw">{g['sub'][:30]}</span><span>@pro_sport.taiwan →</span></div></div>"""


# ---------------------------------------------------------------- 08 Risograph
def riso(g):
    W, L = g["W"], g["L"]
    pink, blue = "#ff48b0", "#0078bf"
    grain = "background-image:radial-gradient(rgba(0,0,0,.18) 1px,transparent 1.3px);background-size:5px 5px"
    return f"""<div class="slide" style="background:#f7f1e3;color:#1a1a1a">
<div class="bg" style="{grain};opacity:.6"></div>
<div style="position:absolute;left:-60px;top:120px;width:620px;height:620px;border-radius:50%;background:{pink};mix-blend-mode:multiply;opacity:.9"></div>
<div style="position:absolute;right:-90px;top:330px;width:560px;height:560px;background:{blue};mix-blend-mode:multiply;opacity:.85;transform:rotate(12deg)"></div>
<div style="position:absolute;left:60px;top:200px;font-family:Bungee;font-size:330px;line-height:.85;color:{blue};mix-blend-mode:multiply">{W['score']}</div>
<div style="position:absolute;left:68px;top:206px;font-family:Bungee;font-size:330px;line-height:.85;color:{pink};mix-blend-mode:multiply;opacity:.8">{W['score']}</div>
<div style="position:absolute;right:60px;top:560px;font-family:Bungee;font-size:220px;line-height:.85;color:#1a1a1a;mix-blend-mode:multiply;opacity:.75">{L['score']}</div>
<div style="position:absolute;left:60px;top:90px;font-family:Bungee;font-size:36px;color:{blue}">{g['badge']} · FINAL · {g['md']}</div>
<div style="position:absolute;left:60px;top:500px;font-size:96px;font-weight:900;mix-blend-mode:multiply" class="nw">{W['short']}</div>
<div style="position:absolute;right:60px;top:820px;font-size:72px;font-weight:900;mix-blend-mode:multiply;color:#333" class="nw">{L['short']}</div>
<div style="position:absolute;left:60px;right:60px;top:960px;background:#1a1a1a;color:#f7f1e3;padding:20px 26px">
 <div class="nw" style="font-size:{R.fit(g['head'], 70, 900)}px;font-weight:900">{g['head']}</div>
 <div class="nw" style="font-size:{R.fit(g['sub'], 28, 900)}px;margin-top:8px;color:{pink}">{g['sub']}</div></div>
<div style="position:absolute;left:60px;right:60px;bottom:52px;display:flex;justify-content:space-between;font-family:Bungee;font-size:24px;color:{blue}">
 <span class="sans" style="color:#333">{foot_text(g)}</span><span>@PRO_SPORT.TAIWAN →</span></div></div>"""


# ---------------------------------------------------------------- 09 Chart as hero
def chart(g):
    a, h = g["away"], g["home"]
    per = g["periods"]
    W_, H_ = 952, 470
    if g["volley"]:   # set-by-set margin bars
        mx = max(abs(p[1] - p[2]) for p in per) or 1
        bw = W_ / len(per)
        svg = ""
        for i, p in enumerate(per):
            m = p[1] - p[2]
            col = a["main"] if m > 0 else h["main"]
            bh = abs(m) / mx * (H_ / 2 - 40)
            y = H_ / 2 - bh if m > 0 else H_ / 2
            svg += (f'<rect x="{i * bw + 30:.0f}" y="{y:.0f}" width="{bw - 60:.0f}" height="{max(bh, 4):.0f}" fill="{col}"/>'
                    f'<text x="{i * bw + bw / 2:.0f}" y="{(y - 14) if m > 0 else (y + bh + 44):.0f}" text-anchor="middle" font-family="Oswald" font-size="38" fill="#fff">{p[1]}-{p[2]}</text>')
        svg += f'<line x1="0" x2="{W_}" y1="{H_ / 2}" y2="{H_ / 2}" stroke="#555" stroke-width="2"/>'
        cap = f"每局分差　上：{a['short']}　下：{h['short']}"
    else:   # cumulative margin after each quarter
        pts = [0] + [p[3] - p[4] for p in per]
        mx = max(abs(x) for x in pts) or 1
        xs = [i * W_ / (len(pts) - 1) for i in range(len(pts))]
        ys = [H_ / 2 - v / mx * (H_ / 2 - 40) for v in pts]
        path = " ".join(f"{'M' if i == 0 else 'L'}{x:.0f},{y:.0f}" for i, (x, y) in enumerate(zip(xs, ys)))
        area = path + f" L{W_},{H_ / 2} L0,{H_ / 2} Z"
        svg = (f'<defs><clipPath id="up"><rect x="0" y="0" width="{W_}" height="{H_ / 2}"/></clipPath>'
               f'<clipPath id="dn"><rect x="0" y="{H_ / 2}" width="{W_}" height="{H_ / 2}"/></clipPath></defs>'
               f'<path d="{area}" fill="{a["main"]}" opacity=".55" clip-path="url(#up)"/><path d="{area}" fill="{h["main"]}" opacity=".55" clip-path="url(#dn)"/>'
               f'<line x1="0" x2="{W_}" y1="{H_ / 2}" y2="{H_ / 2}" stroke="#666" stroke-width="2"/>'
               f'<path d="{path}" fill="none" stroke="#fff" stroke-width="7" stroke-linejoin="round"/>')
        for i, p in enumerate(per):
            svg += f'<text x="{xs[i + 1]:.0f}" y="{H_ - 6}" text-anchor="{"end" if i == len(per) - 1 else "middle"}" font-family="Oswald" font-size="30" fill="#888">{p[0]}</text>'
            svg += f'<circle cx="{xs[i + 1]:.0f}" cy="{ys[i + 1]:.0f}" r="11" fill="#fff"/>'
        cap = f"各節結束時分差　上方：{a['short']}領先　下方：{h['short']}領先"
    return f"""<div class="slide" style="background:#101114">
<div style="position:absolute;left:64px;right:64px;top:100px;display:flex;justify-content:space-between;font-family:Oswald;font-size:30px;color:#888;letter-spacing:4px">
 <span>FINAL · {g['badge']}</span><span>{g['date']}</span></div>
<div style="position:absolute;left:64px;right:64px;top:160px">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 92)}px;font-weight:900">{g['head']}</div>
 <div class="sans nw" style="font-size:{R.fit(g['sub'], 32)}px;color:#aaa;margin-top:10px">{g['sub']}</div></div>
<div style="position:absolute;left:64px;right:64px;top:380px;display:flex;justify-content:space-between;align-items:baseline">
 <div><span class="sans" style="font-size:54px;font-weight:900;color:{a['acc']}">{a['short']}</span>
  <span style="font-family:Oswald;font-size:110px;margin-left:14px">{a['score']}</span></div>
 <div style="text-align:right"><span style="font-family:Oswald;font-size:110px;margin-right:14px">{h['score']}</span>
  <span class="sans" style="font-size:54px;font-weight:900;color:{h['acc']}">{h['short']}</span></div></div>
<svg style="position:absolute;left:64px;top:560px" width="{W_}" height="{H_}" viewBox="0 0 {W_} {H_}">{svg}</svg>
<div class="sans" style="position:absolute;left:64px;top:1050px;font-size:26px;color:#888">{cap}</div>
<div style="position:absolute;left:64px;right:64px;bottom:52px;display:flex;justify-content:space-between;font-size:24px;color:#888;border-top:2px solid #333;padding-top:18px">
 <span class="sans">{foot_text(g)}</span><span style="font-family:Oswald;letter-spacing:3px;color:#fff">@PRO_SPORT.TAIWAN →</span></div></div>"""


# ---------------------------------------------------------------- 10 Minimal big type
def minimal(g):
    W, L = g["W"], g["L"]
    big = int(min(520, 1000 / ((len(str(W["score"])) + len(str(L["score"])) + 0.6) * 0.46)))
    return f"""<div class="slide" style="background:{W['main']};color:{W['ink']}">
<div style="position:absolute;left:64px;top:90px;font-family:Grotesk;font-size:30px;letter-spacing:3px;opacity:.8">{g['badge']} — FINAL — {g['date']}</div>
<div style="position:absolute;left:40px;right:40px;top:170px;font-family:Anton;font-size:{big}px;line-height:.9;letter-spacing:-6px;text-align:center;height:520px;display:flex;align-items:center;justify-content:center">{W['score']}<span style="opacity:.35">:</span>{L['score']}</div>
<div style="position:absolute;left:64px;right:64px;top:700px;display:flex;justify-content:space-between" class="sans">
 <span class="nw" style="font-size:84px;font-weight:900">{W['short']}</span><span class="nw" style="font-size:84px;font-weight:900;opacity:.5">{L['short']}</span></div>
<div style="position:absolute;left:64px;right:64px;top:960px" class="sans">
 <div class="nw" style="font-size:{R.fit(g['head'], 64)}px;font-weight:900">{g['head']}</div>
 <div class="nw" style="font-size:{R.fit(g['sub'], 28)}px;margin-top:10px;opacity:.8">{g['sub']}</div></div>
<div style="position:absolute;left:64px;right:64px;bottom:56px;display:flex;justify-content:space-between;font-family:Grotesk;font-size:22px;opacity:.75">
 <span class="sans">{foot_text(g)}</span><span>@pro_sport.taiwan →</span></div></div>"""


# ---------------------------------------------------------------- 11 Trading card
def card(g):
    W, L = g["W"], g["L"]
    foil = f"linear-gradient(135deg,#f5d76e,#fff7d1 25%,#c9a227 50%,#fff1a8 75%,#b8901c)"
    ls = line_table(g, cell="font-family:Oswald;font-size:30px;padding:4px 0;color:#222;",
                    head_style="font-family:Oswald;font-size:22px;color:#777")
    return f"""<div class="slide" style="background:#14161c">
<div class="bg" style="background:radial-gradient(circle at 50% 40%,{W['main']}66,transparent 60%)"></div>
<div style="position:absolute;left:110px;right:110px;top:110px;bottom:150px;border-radius:30px;padding:18px;background:{foot_text and foil};box-shadow:0 40px 90px rgba(0,0,0,.6)">
 <div style="position:relative;height:100%;border-radius:18px;background:#fbfaf6;overflow:hidden">
  <div style="height:520px;background:linear-gradient(160deg,{W['main']},{W['main']} 55%,{L['main']} 55.2%);position:relative">
   <div style="position:absolute;left:30px;top:24px;font-family:Oswald;font-size:30px;color:#fff;letter-spacing:4px;background:rgba(0,0,0,.35);padding:4px 14px">{g['badge']} · GAME CARD</div>
   <div style="position:absolute;right:34px;top:80px;font-family:Anton;font-size:240px;line-height:.9;color:#fff;text-shadow:6px 6px 0 rgba(0,0,0,.25)">{W['score']}</div>
   <div style="position:absolute;right:40px;top:330px;font-family:Anton;font-size:120px;line-height:.9;color:rgba(255,255,255,.75)">{L['score']}</div>
   <div class="sans nw" style="position:absolute;left:34px;top:140px;font-size:96px;font-weight:900;color:{W['ink']}">{W['short']}</div>
   <div class="sans nw" style="position:absolute;left:34px;top:260px;font-size:44px;font-weight:700;color:{W['ink']};opacity:.85">勝 {L['short']}</div>
   <div style="position:absolute;left:34px;bottom:24px;font-family:Oswald;font-size:28px;color:#fff;background:#111;padding:4px 14px">{g['date']}</div></div>
  <div style="padding:22px 34px">
   <div class="sans nw" style="font-size:{R.fit(g['head'], 52, 760)}px;font-weight:900;color:#111">{g['head']}</div>
   <div style="display:flex;justify-content:space-between;align-items:center;margin-top:14px;border-top:3px solid #111;padding-top:12px">
    <div><div style="font-family:Oswald;font-size:22px;color:#777">PLAYER OF THE GAME</div>
     <div class="sans" style="font-size:44px;font-weight:900;color:#111">{g['star']['name']}</div></div>
    <div style="font-family:Anton;font-size:96px;color:{W['main']}">{g['star']['pts']}<span class="sans" style="font-size:30px;color:#111"> 分</span></div></div>
   <div style="margin-top:10px">{ls}</div></div></div></div>
<div style="position:absolute;left:110px;right:110px;bottom:64px;display:flex;justify-content:space-between;font-family:Oswald;font-size:26px;color:#aaa;letter-spacing:2px">
 <span class="sans" style="font-size:22px">{foot_text(g)}</span><span>@PRO_SPORT.TAIWAN →</span></div></div>"""


# ---------------------------------------------------------------- 12 Constructivist
def construct(g):
    W, L = g["W"], g["L"]
    red = "#d52b1e"
    return f"""<div class="slide" style="background:#ebe3d0;color:#111">
<div style="position:absolute;left:-200px;top:560px;width:1600px;height:220px;background:{red};transform:rotate(-24deg)"></div>
<div style="position:absolute;left:-200px;top:790px;width:1600px;height:60px;background:#111;transform:rotate(-24deg)"></div>
<div style="position:absolute;right:80px;top:110px;width:380px;height:380px;border-radius:50%;background:#111"></div>
<div style="position:absolute;right:80px;top:110px;width:380px;height:380px;display:flex;align-items:center;justify-content:center;font-family:Oswald;font-size:190px;color:#ebe3d0">{W['score']}</div>
<div style="position:absolute;left:60px;top:110px;font-family:Oswald;font-size:40px;letter-spacing:8px;background:#111;color:#ebe3d0;padding:6px 18px">{g['badge']} 終場</div>
<div class="sans nw" style="position:absolute;left:60px;top:200px;font-size:150px;font-weight:900;line-height:1">{W['short']}</div>
<div class="sans" style="position:absolute;left:60px;top:370px;font-size:44px;font-weight:900;color:{red}">勝 ▶</div>
<div style="position:absolute;left:520px;top:560px;transform:rotate(-24deg);transform-origin:left top;font-family:Oswald;font-size:120px;color:#ebe3d0;white-space:nowrap">{L['short'] and ''}<span class="sans" style="font-weight:900;font-size:90px">{L['short']}</span> {L['score']}</div>
<div style="position:absolute;left:40px;right:40px;top:1010px;background:#ebe3d0;padding:16px 20px;border-left:18px solid #111">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 80, 920)}px;font-weight:900">{g['head']}</div>
 <div class="sans nw" style="font-size:{R.fit(g['sub'], 30, 920)}px;margin-top:10px;color:#444">{g['sub']}</div></div>
<div style="position:absolute;left:60px;right:60px;bottom:52px;display:flex;justify-content:space-between;font-family:Oswald;font-size:24px;letter-spacing:2px">
 <span class="sans">{foot_text(g)}</span><span>@PRO_SPORT.TAIWAN ▶</span></div></div>"""


# ---------------------------------------------------------------- 13 Halftone comic
def comic(g):
    W, L = g["W"], g["L"]
    yellow = "#ffd400"
    dots = f"background-image:radial-gradient({W['main']} 30%,transparent 32%);background-size:26px 26px"
    burst = "polygon(50% 0%,61% 26%,90% 10%,76% 38%,100% 50%,76% 62%,90% 90%,61% 74%,50% 100%,39% 74%,10% 90%,24% 62%,0% 50%,24% 38%,10% 10%,39% 26%)"
    return f"""<div class="slide" style="background:#fff;color:#111">
<div class="bg" style="{dots};opacity:.35"></div>
<div style="position:absolute;left:50px;top:220px;width:640px;height:640px;background:{yellow};clip-path:{burst}"></div>
<div style="position:absolute;left:50px;top:220px;width:640px;height:640px;display:flex;flex-direction:column;align-items:center;justify-content:center">
 <div class="sans nw" style="font-size:96px;font-weight:900;-webkit-text-stroke:3px #111">{W['short']}</div>
 <div style="font-family:Bungee;font-size:200px;line-height:.9;color:#e4002b;-webkit-text-stroke:6px #111">{W['score']}</div></div>
<div style="position:absolute;right:60px;top:620px;background:#fff;border:6px solid #111;border-radius:24px;padding:16px 28px;transform:rotate(4deg);box-shadow:10px 10px 0 #111">
 <div class="sans nw" style="font-size:54px;font-weight:900;color:#666">{L['short']}</div>
 <div style="font-family:Bungee;font-size:110px;line-height:1;color:#666">{L['score']}</div></div>
<div style="position:absolute;left:50px;top:80px;background:#111;color:{yellow};font-family:Bungee;font-size:44px;padding:8px 22px;transform:rotate(-3deg)">{g['badge']} FINAL!</div>
<div style="position:absolute;right:60px;top:90px;font-family:Bungee;font-size:32px">{g['md']}</div>
<div style="position:absolute;left:50px;right:60px;top:950px;background:{yellow};border:6px solid #111;padding:18px 26px;box-shadow:10px 10px 0 #111">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 76, 900)}px;font-weight:900">{g['head']}</div>
 <div class="sans nw" style="font-size:{R.fit(g['sub'], 28, 900)}px;margin-top:6px">{g['sub']}</div></div>
<div style="position:absolute;left:50px;right:60px;bottom:52px;display:flex;justify-content:space-between;font-family:Bungee;font-size:22px">
 <span class="sans">{foot_text(g)}</span><span>@PRO_SPORT.TAIWAN →</span></div></div>"""


# ---------------------------------------------------------------- 14 Retro 90s
def retro(g):
    W, L = g["W"], g["L"]
    stripes = f"background:linear-gradient(180deg,#ff6b1a 0 20%,#ffb000 20% 40%,{W['main']} 40% 60%,#7a2cff 60% 80%,#111 80%)"
    return f"""<div class="slide" style="background:#111">
<div style="position:absolute;left:-100px;right:-100px;top:620px;height:300px;{stripes};transform:skewY(-8deg)"></div>
<div style="position:absolute;left:60px;top:100px;font-family:Bungee;font-size:40px;color:#ffb000;transform:skewX(-10deg)">{g['badge']} ★ FINAL ★ {g['md']}</div>
<div style="position:absolute;left:50px;top:180px;font-family:Anton;font-style:italic;font-size:360px;line-height:.85;color:#fff;transform:skewX(-10deg);
 text-shadow:10px 10px 0 #ff6b1a,20px 20px 0 #7a2cff">{W['score']}</div>
<div class="sans nw" style="position:absolute;right:60px;top:240px;font-size:110px;font-weight:900;color:#fff;transform:skewX(-10deg);text-shadow:6px 6px 0 #ff6b1a">{W['short']}</div>
<div class="sans nw" style="position:absolute;right:60px;top:400px;font-size:56px;font-weight:900;color:#aaa;transform:skewX(-10deg)">vs {L['short']} <span style="font-family:Anton;font-size:90px">{L['score']}</span></div>
<div style="position:absolute;left:60px;right:60px;top:1000px;transform:skewX(-6deg)">
 <div class="sans nw" style="font-size:{R.fit(g['head'], 80, 940)}px;font-weight:900;color:#fff">{g['head']}</div>
 <div class="sans nw" style="font-size:{R.fit(g['sub'], 30, 940)}px;margin-top:10px;color:#ffb000">{g['sub']}</div></div>
<div style="position:absolute;left:60px;right:60px;bottom:52px;display:flex;justify-content:space-between;font-family:Bungee;font-size:22px;color:#ff6b1a">
 <span class="sans" style="color:#aaa">{foot_text(g)}</span><span>@PRO_SPORT.TAIWAN →</span></div></div>"""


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
