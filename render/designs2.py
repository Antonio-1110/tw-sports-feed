"""
Cover designs 15-30 (designs.py holds 1-14). Same contract as designs.py:
  * fn(g) -> HTML of a 1080x1350 slide; g comes from designs.game_from()
  * every team-owned element carries data-team="away|home" and uses only that team's colours
  * both names and scores shown; text >= 30 px; the league tab (top right) and handle via league_bar(g)
  * laid out for the full canvas: keep clear of the tab (x > 780, y < 150), 48 px side margins,
    and the handle at the bottom right (y > 1250)
Type, shapes and colour only: no logos, no photos.
"""
from __future__ import annotations

import designs as D
import render as R


def _fit(text, size, width):
    return R.fit(str(text), size, width)


def _surface(t):
    """A team's colour that shows on a dark page (field, or ink when the field is near black)."""
    return t["main"] if R.contrast(t["main"]) >= 1.6 else t["acc"]


def _periods_row(g, cell_bg="rgba(255,255,255,.08)", ink="#fff", label="#bbb", win_style=None):
    cells = ""
    for lab, a, h, _, _ in g["periods"]:
        cells += f"""<div style="flex:1;text-align:center;background:{cell_bg};padding:10px 0">
 <div style="font-family:Chakra;font-size:30px;color:{label}">{lab}</div>
 <div style="font-family:Oswald;font-size:44px;color:{ink}"><span data-team="away" style="{win_style(g['away']) if win_style and a > h else ''}">{a}</span>-<span data-team="home" style="{win_style(g['home']) if win_style and h > a else ''}">{h}</span></div></div>"""
    return f'<div style="display:flex;gap:8px">{cells}</div>'


def _head(g, color="#fff", size=84, width=960, sub_color="#bbb", align="left", font="sans"):
    return f"""<div class="{font} nw" style="font-size:{_fit(g['head'], size, width)}px;font-weight:900;color:{color};text-align:{align}">{g['head']}</div>
 <div class="sans nw" style="font-size:{max(34, _fit(g['sub'], 42, width))}px;margin-top:10px;color:{sub_color};text-align:{align}">{g['sub']}</div>"""


# ---------------------------------------------------------------- 15 Diagonal split
def split(g):
    a, h = g["away"], g["home"]
    win = g["win"]

    def half(t, poly, x, align):
        tag = '<div style="font-family:Chakra;font-size:34px;letter-spacing:6px;margin-bottom:8px">WIN</div>' if t["side"] == win else ""
        return f"""<div data-team="{t['side']}" style="position:absolute;inset:0;background:{t['main']};clip-path:polygon({poly})"></div>
<div data-team="{t['side']}" style="position:absolute;{x};top:{230 if t['side'] == 'away' else 500}px;text-align:{align};color:{t['ink']}">
 {tag}<div class="sans nw" style="font-size:{_fit(t['short'], 120, 440)}px;font-weight:900;line-height:1">{t['short']}</div>
 <div style="font-family:Anton;font-size:{260 if len(str(t['score'])) < 3 else 210}px;line-height:.95">{t['score']}</div></div>"""
    return f"""<div class="slide" style="background:#0d0d10">
{half(a, "0 0,100% 0,100% 12%,0 72%", "left:64px", "left")}
{half(h, "0 72%,100% 12%,100% 82%,0 82%", "right:64px", "right")}
<div style="position:absolute;left:0;right:0;top:82%;bottom:0;background:#0d0d10"></div>
<div style="position:absolute;left:56px;right:56px;top:1116px">{_head(g, size=72, width=690)}</div>
{D.league_bar(g)}</div>"""


# ---------------------------------------------------------------- 16 Stacked bands
def stack(g):
    W, L = g["W"], g["L"]
    return f"""<div class="slide" style="background:#111">
<div data-team="{W['side']}" style="position:absolute;left:0;right:0;top:170px;height:420px;background:{W['main']};color:{W['ink']};
 display:flex;align-items:center;justify-content:space-between;padding:0 64px">
 <span class="sans nw" style="font-size:{_fit(W['short'], 190, 520)}px;font-weight:900">{W['short']}</span>
 <span style="font-family:Anton;font-size:{300 if len(str(W['score'])) < 3 else 250}px">{W['score']}</span></div>
<div data-team="{L['side']}" style="position:absolute;left:0;right:0;top:590px;height:250px;background:{L['main']};color:{L['ink']};
 display:flex;align-items:center;justify-content:space-between;padding:0 64px;opacity:.92">
 <span class="sans nw" style="font-size:{_fit(L['short'], 120, 520)}px;font-weight:900">{L['short']}</span>
 <span style="font-family:Anton;font-size:{190 if len(str(L['score'])) < 3 else 160}px">{L['score']}</span></div>
<div style="position:absolute;left:64px;top:60px;font-family:Chakra;font-size:40px;letter-spacing:10px;color:#fff">FINAL</div>
<div style="position:absolute;left:64px;right:64px;top:900px">{_head(g, size=80, width=950)}</div>
{D.league_bar(g)}</div>"""


# ---------------------------------------------------------------- 17 TV score bug
def scorebug(g):
    a, h = g["away"], g["home"]

    def row(t):
        win = t["side"] == g["win"]
        return f"""<div data-team="{t['side']}" style="display:flex;align-items:center;height:150px;background:{'#1d1f26' if win else '#15161b'}">
 <div style="width:26px;align-self:stretch;background:{_surface(t)}"></div>
 <div class="sans nw" style="flex:1;padding-left:34px;font-size:{_fit(t['short'], 84, 520)}px;font-weight:900;color:{'#fff' if win else '#aaa'}">{t['short']}</div>
 <div style="width:250px;text-align:center;font-family:Oswald;font-size:110px;color:{'#fff' if win else '#999'}">{t['score']}</div>
 <div style="width:60px;font-size:44px;color:{_surface(t)}">{'◀' if win else ''}</div></div>"""
    return f"""<div class="slide" style="background:radial-gradient(ellipse at 50% 20%,#2a2d38 0,#0b0c10 70%)">
<div style="position:absolute;left:64px;right:64px;top:200px">{_head(g, size=80, width=950)}</div>
<div style="position:absolute;left:64px;right:64px;top:470px;border-radius:18px;overflow:hidden;box-shadow:0 30px 80px rgba(0,0,0,.6)">
 <div style="background:#fff;color:#111;font-family:Chakra;font-size:36px;letter-spacing:8px;padding:12px 30px">FINAL · 終場</div>
 {row(a)}{row(h)}</div>
<div style="position:absolute;left:64px;right:64px;top:930px">{_periods_row(g, win_style=lambda t: f"color:{t['acc']}")}</div>
{D.league_bar(g)}</div>"""


# ---------------------------------------------------------------- 18 Bracket
def bracket(g):
    a, h = g["away"], g["home"]
    W = g["W"]

    def box(t, top):
        return f"""<div data-team="{t['side']}" style="position:absolute;left:64px;top:{top}px;width:520px;height:170px;border:5px solid {_surface(t)};
 background:#141824;display:flex;align-items:center;justify-content:space-between;padding:0 34px">
 <span class="sans nw" style="font-size:{_fit(t['short'], 80, 300)}px;font-weight:900;color:#fff">{t['short']}</span>
 <span style="font-family:Oswald;font-size:100px;color:{t['acc'] if t['side'] == g['win'] else '#888'}">{t['score']}</span></div>"""
    return f"""<div class="slide" style="background:#0c0f18">
<div style="position:absolute;left:64px;top:110px;font-family:Chakra;font-size:40px;letter-spacing:10px;color:#9aa3b8">FINAL</div>
{box(a, 230)}{box(h, 560)}
<div style="position:absolute;left:584px;top:312px;width:90px;height:333px;border:5px solid #556;border-left:none"></div>
<div style="position:absolute;left:674px;top:476px;width:60px;height:5px;background:#556"></div>
<div data-team="{W['side']}" style="position:absolute;left:734px;top:394px;width:290px;height:170px;background:{W['main']};color:{W['ink']};
 display:flex;flex-direction:column;align-items:center;justify-content:center">
 <div style="font-family:Chakra;font-size:34px;letter-spacing:6px">WIN</div>
 <div class="sans nw" style="font-size:{_fit(W['short'], 76, 250)}px;font-weight:900">{W['short']}</div></div>
<div style="position:absolute;left:64px;right:64px;top:890px">{_head(g, size=80, width=950)}</div>
{D.league_bar(g)}</div>"""


# ---------------------------------------------------------------- 19 Rubber stamp
def stamp(g):
    W, L = g["W"], g["L"]
    wc, lc = D.on_light(W["main"]), D.on_light(L["main"])
    return f"""<div class="slide" style="background:#f2ead8;color:#2a2520">
<div style="position:absolute;left:64px;top:90px;font-family:Plex;font-size:40px;letter-spacing:4px">比賽紀錄 · {g['md']}{g['weekday']}</div>
<div style="position:absolute;left:64px;right:64px;top:150px;border-top:4px solid #2a2520"></div>
<div data-team="{W['side']}" style="position:absolute;left:140px;top:230px;width:560px;height:560px;border-radius:50%;border:16px double {wc};
 color:{wc};transform:rotate(-12deg);display:flex;flex-direction:column;align-items:center;justify-content:center;opacity:.92">
 <div style="font-family:Chakra;font-size:48px;letter-spacing:12px">WINNER</div>
 <div class="sans nw" style="font-size:{_fit(W['short'], 130, 420)}px;font-weight:900;line-height:1.1">{W['short']}</div>
 <div style="font-family:Anton;font-size:{170 if len(str(W['score'])) < 3 else 140}px;line-height:1">{W['score']}</div></div>
<div data-team="{L['side']}" style="position:absolute;right:80px;top:640px;border:8px solid {lc};color:{lc};padding:14px 30px;transform:rotate(6deg);opacity:.75;text-align:center">
 <div class="sans nw" style="font-size:{_fit(L['short'], 70, 300)}px;font-weight:900">{L['short']}</div>
 <div style="font-family:Anton;font-size:100px;line-height:1">{L['score']}</div></div>
<div style="position:absolute;left:64px;right:64px;top:960px">{_head(g, color="#2a2520", size=78, width=950, sub_color="#5a5248")}</div>
{D.league_bar(g)}</div>"""


# ---------------------------------------------------------------- 20 Magazine cover
def magazine(g):
    W, L = g["W"], g["L"]
    return f"""<div class="slide" style="color:{W['ink']}">
<div data-team="{W['side']}" style="position:absolute;inset:0;background:{W['main']}"></div>
<div style="position:absolute;left:56px;top:40px;font-family:Archivo;font-size:118px;line-height:1;letter-spacing:-3px">SPORT TW</div>
<div style="position:absolute;left:60px;top:175px;font-family:Chakra;font-size:32px;letter-spacing:6px">{g["date"]} · 賽果特輯</div>
<div style="position:absolute;left:56px;top:300px;font-family:Anton;font-size:{420 if len(str(W['score'])) < 3 else 330}px;line-height:.9;opacity:.95">{W['score']}</div>
<div class="sans nw" style="position:absolute;left:60px;top:690px;font-size:{_fit(W['short'] + '勝', 150, 600)}px;font-weight:900">{W['short']}勝</div>
<div data-team="{L['side']}" style="position:absolute;right:64px;top:430px;width:300px;height:300px;border-radius:50%;background:{L['main']};color:{L['ink']};
 display:flex;flex-direction:column;align-items:center;justify-content:center;box-shadow:0 20px 50px rgba(0,0,0,.35)">
 <div class="sans nw" style="font-size:{_fit(L['short'], 70, 230)}px;font-weight:900">{L['short']}</div>
 <div style="font-family:Anton;font-size:110px;line-height:1">{L['score']}</div></div>
<div style="position:absolute;left:60px;right:64px;top:930px;border-top:5px solid currentColor;padding-top:24px">
 <div class="serif nw" style="font-size:{_fit(g['head'], 86, 950)}px;font-weight:900">{g['head']}</div>
 <div class="sans nw" style="font-size:{max(34, _fit(g['sub'], 42, 950))}px;margin-top:10px;opacity:.85">{g['sub']}</div></div>
{D.league_bar(g)}</div>"""


# ---------------------------------------------------------------- 21 Duotone gradient
def gradient(g):
    a, h = g["away"], g["home"]
    return f"""<div class="slide" style="background:#0b0b0e">
<div data-team="away" style="position:absolute;inset:0;background:linear-gradient(135deg,{a['main']} 0,{a['main']} 30%,transparent 62%)"></div>
<div data-team="home" style="position:absolute;inset:0;background:linear-gradient(315deg,{h['main']} 0,{h['main']} 30%,transparent 62%)"></div>
<div style="position:absolute;inset:0;background:radial-gradient(ellipse at 50% 50%,rgba(8,8,10,.55) 0,transparent 70%)"></div>
<div style="position:absolute;left:0;right:0;top:330px;display:flex;justify-content:center;align-items:flex-end;gap:40px;color:#fff;text-shadow:0 10px 40px rgba(0,0,0,.5)">
 <div data-team="away" style="text-align:center"><div class="sans nw" style="font-size:{_fit(a['short'], 80, 400)}px;font-weight:900">{a['short']}</div>
  <div style="font-family:Anton;font-size:{260 if len(str(a['score'])) < 3 else 220}px;line-height:1;opacity:{1 if g['win'] == 'away' else .6}">{a['score']}</div></div>
 <div style="font-family:Anton;font-size:120px;opacity:.5;padding-bottom:60px">:</div>
 <div data-team="home" style="text-align:center"><div class="sans nw" style="font-size:{_fit(h['short'], 80, 400)}px;font-weight:900">{h['short']}</div>
  <div style="font-family:Anton;font-size:{260 if len(str(h['score'])) < 3 else 220}px;line-height:1;opacity:{1 if g['win'] == 'home' else .6}">{h['score']}</div></div></div>
<div style="position:absolute;left:64px;right:64px;top:900px;text-shadow:0 6px 24px rgba(0,0,0,.6)">{_head(g, size=84, width=950, sub_color="#eee", align="center")}</div>
{D.league_bar(g)}</div>"""


# ---------------------------------------------------------------- 22 Arcade pixel
def pixel(g):
    a, h = g["away"], g["home"]

    def line(t, n):
        win = t["side"] == g["win"]
        return f"""<div data-team="{t['side']}" style="display:flex;align-items:center;justify-content:space-between;font-family:VT323;color:{D.glow(_surface(t))};margin-top:24px">
 <span style="font-size:64px">{n}P</span>
 <span class="sans nw" style="flex:1;margin-left:30px;font-size:{_fit(t['short'], 80, 430)}px;font-weight:900">{t['short']}</span>
 <span style="font-size:170px;line-height:.9">{t['score']}</span><span style="width:70px;font-size:64px;text-align:right">{'★' if win else ''}</span></div>"""
    return f"""<div class="slide" style="background:#050508;background-image:linear-gradient(rgba(255,255,255,.04) 2px,transparent 2px),linear-gradient(90deg,rgba(255,255,255,.04) 2px,transparent 2px);background-size:24px 24px">
<div style="position:absolute;left:64px;top:150px;font-family:VT323;font-size:110px;color:#fff;letter-spacing:6px">FINAL SCORE</div>
<div style="position:absolute;left:64px;right:64px;top:320px;border:6px solid #fff;padding:20px 40px 40px">{line(a, 1)}{line(h, 2)}</div>
<div style="position:absolute;left:64px;right:64px;top:820px;font-family:VT323;font-size:60px;color:#9f9">&gt; {g['unit']}分：{'  '.join(f'{p[1]}-{p[2]}' for p in g['periods'])}</div>
<div style="position:absolute;left:64px;right:64px;top:940px">{_head(g, size=78, width=950)}</div>
{D.league_bar(g)}</div>"""


# ---------------------------------------------------------------- 23 Court lines
def court(g):
    a, h = g["away"], g["home"]

    def side(t, x, align):
        return f"""<div data-team="{t['side']}" style="position:absolute;{x};top:330px;width:420px;text-align:{align}">
 <div class="sans nw" style="font-size:{_fit(t['short'], 96, 420)}px;font-weight:900;color:{t['acc']}">{t['short']}</div>
 <div style="font-family:Anton;font-size:{240 if len(str(t['score'])) < 3 else 200}px;line-height:1;color:{'#fff' if t['side'] == g['win'] else '#8a8a8a'}">{t['score']}</div></div>"""
    return f"""<div class="slide" style="background:#1b1714">
<div style="position:absolute;left:64px;right:64px;top:180px;height:720px;border:6px solid rgba(255,255,255,.55)"></div>
<div style="position:absolute;left:537px;top:180px;width:6px;height:720px;background:rgba(255,255,255,.55)"></div>
<div style="position:absolute;left:400px;top:400px;width:280px;height:280px;border:6px solid rgba(255,255,255,.55);border-radius:50%"></div>
<div data-team="away" style="position:absolute;left:70px;top:186px;width:467px;height:708px;background:{a['main']};opacity:.22"></div>
<div data-team="home" style="position:absolute;left:543px;top:186px;width:467px;height:708px;background:{h['main']};opacity:.22"></div>
{side(a, "left:96px", "left")}{side(h, "right:96px", "right")}
<div style="position:absolute;left:64px;top:100px;font-family:Chakra;font-size:38px;letter-spacing:10px;color:#bbb">FINAL · 終場</div>
<div style="position:absolute;left:64px;right:64px;top:950px">{_head(g, size=80, width=950)}</div>
{D.league_bar(g)}</div>"""


# ---------------------------------------------------------------- 24 Receipt
def receipt(g):
    a, h = g["away"], g["home"]
    rows = "".join(f"""<div style="display:flex;justify-content:space-between"><span>{lab}</span><span>{x} : {y}</span></div>""" for lab, x, y, _, _ in g["periods"])
    W = g["W"]
    return f"""<div class="slide" style="background:#2a2c31">
<div style="position:absolute;left:150px;right:150px;top:150px;bottom:110px;background:#fbfaf5;color:#222;transform:rotate(-2deg);
 box-shadow:0 30px 70px rgba(0,0,0,.5);padding:40px 50px;font-family:Plex;font-size:40px;line-height:1.5">
 <div style="text-align:center;font-size:50px;font-weight:700">賽果收據</div>
 <div style="text-align:center;font-size:32px;color:#555">{g['date']} {g['weekday']}</div>
 <div style="border-top:4px dashed #999;margin:18px 0"></div>
 <div style="display:flex;justify-content:space-between;font-size:36px;color:#555"><span>{g['unit']}</span><span data-team="away">{a['short']}</span><span data-team="home">{h['short']}</span></div>
 {rows}
 <div style="border-top:4px dashed #999;margin:18px 0"></div>
 <div style="display:flex;justify-content:space-between;font-size:64px;font-weight:700"><span>TOTAL</span>
  <span><span data-team="away" style="color:{D.on_light(a['main'])}">{a['score']}</span> : <span data-team="home" style="color:{D.on_light(h['main'])}">{h['score']}</span></span></div>
 <div data-team="{W['side']}" class="nw" style="margin-top:16px;font-size:48px;font-weight:700;color:{D.on_light(W['main'])}">勝 ▸ {W['short']}</div>
 <div class="sans nw" style="margin-top:20px;font-size:{_fit(g['head'], 50, 660)}px;font-weight:900">{g['head']}</div>
 <div style="margin-top:20px;font-size:32px;color:#777;letter-spacing:2px">*** 謝謝觀賽 ***</div></div>
{D.league_bar(g)}</div>"""


# ---------------------------------------------------------------- 25 Neon sign
def neon(g):
    a, h = g["away"], g["home"]

    def sign(t, top):
        c = D.glow(_surface(t))
        win = t["side"] == g["win"]
        return f"""<div data-team="{t['side']}" style="position:absolute;left:104px;right:104px;top:{top}px;display:flex;align-items:center;justify-content:space-between">
 <span data-a="flicker:{.5 if t['side'] == 'away' else 1.0}:.8{'' if win else '|dim:0:0'}" class="sans nw" style="font-size:{_fit(t['short'], 140, 520)}px;font-weight:900;color:#fff;text-shadow:0 0 8px {c},0 0 24px {c},0 0 60px {c};opacity:{1 if win else .7}">{t['short']}</span>
 <span data-a="flicker:{.8 if t['side'] == 'away' else 1.3}:.8{'' if win else '|dim:0:0'}" style="font-family:Bebas;font-size:240px;line-height:1;color:#fff;text-shadow:0 0 10px {c},0 0 30px {c},0 0 70px {c};opacity:{1 if win else .7}">{t['score']}</span></div>"""
    ca, ch = D.glow(_surface(a)), D.glow(_surface(h))
    cw = ch if g["win"] == "home" else ca
    # dark brick wall (SVG pattern), each sign's colour spilling onto it, and a vignette
    from urllib.parse import quote
    svg = ("<svg xmlns='http://www.w3.org/2000/svg' width='240' height='120'><g fill='none' stroke='#fff' "
           "stroke-opacity='.11' stroke-width='4'><path d='M0 2H240M0 62H240M2 2V62M122 62V120'/></g></svg>")
    brick = f"url(data:image/svg+xml,{quote(svg, safe='')})"
    wall = (f"background:radial-gradient(ellipse 760px 300px at 50% 420px,{ca}30,transparent 70%),"
            f"radial-gradient(ellipse 760px 300px at 50% 710px,{ch}30,transparent 70%),"
            f"radial-gradient(ellipse at 50% 45%,transparent 40%,#000000a8 100%),{brick},#0d0a12")
    return f"""<div class="slide" style="{wall}">
<div data-a="flicker:.2:.9" style="position:absolute;left:52px;right:52px;top:262px;height:590px;border:6px solid #fff;border-radius:34px;
 box-shadow:0 0 10px {cw},0 0 34px {cw},0 0 80px {cw}88,inset 0 0 10px {cw},inset 0 0 34px {cw}88"></div>
<div data-a="flicker:0:.9" style="position:absolute;left:64px;top:140px;font-family:Bebas;font-size:80px;letter-spacing:12px;color:#fff;text-shadow:0 0 12px #fff">FINAL</div>
{sign(a, 290)}{sign(h, 580)}
<div data-a="fadeUp:2.0:.6" style="position:absolute;left:64px;right:64px;top:930px">{_head(g, size=80, width=950)}</div>
{D.league_bar(g)}</div>"""


# ---------------------------------------------------------------- 26 Tape labels
def tape(g):
    W, L = g["W"], g["L"]

    def label(t, left, top, rot, big):
        return f"""<div data-team="{t['side']}" style="position:absolute;left:{left}px;top:{top}px;transform:rotate({rot}deg);background:#fffdf7;color:#1d1d1d;
 padding:30px 50px;box-shadow:0 12px 30px rgba(0,0,0,.25)">
 <div style="position:absolute;left:50%;top:-26px;width:220px;height:56px;margin-left:-110px;background:{t['main']};opacity:.85;transform:rotate(-3deg)"></div>
 <div class="sans nw" style="font-size:{_fit(t['short'], 100 if big else 72, 440)}px;font-weight:900;color:{D.on_light(t['main'])}">{t['short']}{' 勝' if big else ''}</div>
 <div style="font-family:Anton;font-size:{230 if big else 150}px;line-height:1">{t['score']}</div></div>"""
    return f"""<div class="slide" style="background:#c8a77c;background-image:radial-gradient(rgba(0,0,0,.06) 2px,transparent 2px);background-size:18px 18px">
<div style="position:absolute;left:64px;top:100px;font-family:Plex;font-size:40px;color:#3a2d1f">{g['md']}{g['weekday']} 終場</div>
{label(W, 70, 220, -4, True)}{label(L, 600, 520, 5, False)}
<div style="position:absolute;left:64px;right:64px;top:930px;background:#1d1d1d;padding:26px 34px;transform:rotate(-1deg)">{_head(g, size=72, width=900)}</div>
{D.league_bar(g)}</div>"""


# ---------------------------------------------------------------- 27 Outline numerals
def outline(g):
    W, L = g["W"], g["L"]
    return f"""<div class="slide" style="background:#0a0a0c">
<div data-team="{W['side']}" style="position:absolute;left:56px;top:150px;font-family:Anton;font-size:{440 if len(str(W['score'])) < 3 else 360}px;line-height:1;
 color:transparent;-webkit-text-stroke:8px {W['acc']}">{W['score']}</div>
<div data-team="{L['side']}" style="position:absolute;right:56px;top:520px;font-family:Anton;font-size:{300 if len(str(L['score'])) < 3 else 250}px;line-height:1;
 color:transparent;-webkit-text-stroke:6px {L['acc']};opacity:.8">{L['score']}</div>
<div data-team="{W['side']}" class="sans nw" style="position:absolute;left:64px;top:640px;font-size:{_fit(W['short'], 110, 460)}px;font-weight:900;color:{W['acc']}">{W['short']}</div>
<div data-team="{L['side']}" class="sans nw" style="position:absolute;right:64px;top:870px;font-size:{_fit(L['short'], 72, 420)}px;font-weight:900;color:#bbb">{L['short']}</div>
<div style="position:absolute;left:64px;right:64px;top:1000px">{_head(g, size=76, width=950)}</div>
{D.league_bar(g)}</div>"""


# ---------------------------------------------------------------- 28 Bauhaus shapes
def bauhaus(g):
    W, L = g["W"], g["L"]
    return f"""<div class="slide" style="background:#f1ece2;color:#151515">
<div data-team="{W['side']}" style="position:absolute;left:60px;top:170px;width:560px;height:560px;border-radius:50%;background:{W['main']};color:{W['ink']};
 display:flex;flex-direction:column;align-items:center;justify-content:center">
 <div class="sans nw" style="font-size:{_fit(W['short'], 110, 420)}px;font-weight:900">{W['short']}</div>
 <div style="font-family:Anton;font-size:{230 if len(str(W['score'])) < 3 else 190}px;line-height:1">{W['score']}</div></div>
<div data-team="{L['side']}" style="position:absolute;left:640px;top:450px;width:380px;height:380px;background:{L['main']};color:{L['ink']};
 display:flex;flex-direction:column;align-items:center;justify-content:center">
 <div class="sans nw" style="font-size:{_fit(L['short'], 76, 320)}px;font-weight:900">{L['short']}</div>
 <div style="font-family:Anton;font-size:{150 if len(str(L['score'])) < 3 else 120}px;line-height:1">{L['score']}</div></div>
<div style="position:absolute;left:700px;top:190px;width:0;height:0;border-left:130px solid transparent;border-right:130px solid transparent;border-bottom:220px solid #151515"></div>
<div style="position:absolute;left:60px;top:860px;width:960px;height:12px;background:#151515"></div>
<div style="position:absolute;left:64px;right:64px;top:910px">{_head(g, color="#151515", size=80, width=950, sub_color="#444")}</div>
{D.league_bar(g)}</div>"""


# ---------------------------------------------------------------- 29 Fighting game
def fighter(g):
    """Fighting-game look. The 'health bar' is one segment per quarter/set, lit where that team won it."""
    a, h = g["away"], g["home"]

    def bar(t, align):
        mine = [(p[1] > p[2]) if t["side"] == "away" else (p[2] > p[1]) for p in g["periods"]]
        segs = "".join(f'<div style="flex:1;background:{_surface(t) if w else "#2a2030"}"></div>' for w in (mine[::-1] if align == "right" else mine))
        return f"""<div data-team="{t['side']}" style="flex:1;text-align:{align}">
 <div class="sans nw" style="font-size:{_fit(t['short'], 70, 420)}px;font-weight:900;color:{t['acc']}">{t['short']}</div>
 <div style="height:44px;border:4px solid {t['acc']};margin-top:10px;display:flex;gap:4px;background:{t['acc']}">{segs}</div>
 <div style="font-family:Chakra;font-size:30px;color:#bbb;margin-top:8px">贏 {sum(mine)} {g['unit']}</div>
 <div style="font-family:Anton;font-size:{220 if len(str(t['score'])) < 3 else 180}px;line-height:1;margin-top:10px;color:{t['acc'] if t['side'] == g['win'] else '#888'}">{t['score']}</div></div>"""
    W = g["W"]
    return f"""<div class="slide" style="background:linear-gradient(180deg,#1a0f2e 0,#0a0a12 60%)">
<div style="position:absolute;left:64px;right:64px;top:170px;display:flex;gap:60px">{bar(a, 'left')}{bar(h, 'right')}</div>
<div style="position:absolute;left:0;right:0;top:360px;text-align:center;font-family:Bungee;font-size:110px;color:#fff;opacity:.85">VS</div>
<div data-team="{W['side']}" style="position:absolute;left:0;right:0;top:700px;text-align:center;font-family:Bungee;font-size:96px;color:{W['acc']};text-shadow:6px 6px 0 #000">{W['short']} WIN</div>
<div style="position:absolute;left:64px;right:64px;top:930px">{_head(g, size=78, width=950, align="center")}</div>
{D.league_bar(g)}</div>"""


# ---------------------------------------------------------------- 30 Big type
def typo(g):
    W, L = g["W"], g["L"]
    head = g["head"]
    per_line = max(4, (len(head) + 1) // 2)
    lines = [head[i:i + per_line] for i in range(0, len(head), per_line)][:3]
    size = min(200, int(950 / max(len(x) for x in lines)))
    return f"""<div class="slide" style="background:#f4f2ee;color:#111">
<div data-team="{W['side']}" class="sans" style="position:absolute;left:56px;right:56px;top:170px;font-size:{size}px;font-weight:900;line-height:1.05;color:{D.on_light(W['main'])}">
 {'<br>'.join(lines)}</div>
<div class="sans nw" style="position:absolute;left:60px;right:60px;top:{170 + int(size * 1.05 * len(lines)) + 30}px;font-size:{max(34, _fit(g['sub'], 44, 950))}px;color:#444">{g['sub']}</div>
<div style="position:absolute;left:56px;right:56px;top:900px;border-top:8px solid #111;padding-top:24px;display:flex;justify-content:space-between;align-items:flex-end">
 <div data-team="{W['side']}"><div class="sans nw" style="font-size:{_fit(W['short'], 64, 400)}px;font-weight:900;color:{D.on_light(W['main'])}">{W['short']}</div>
  <div style="font-family:Anton;font-size:{200 if len(str(W['score'])) < 3 else 170}px;line-height:1">{W['score']}</div></div>
 <div style="font-family:Anton;font-size:100px;color:#999;padding-bottom:30px">—</div>
 <div data-team="{L['side']}" style="text-align:right"><div class="sans nw" style="font-size:{_fit(L['short'], 64, 400)}px;font-weight:900;color:{D.on_light(L['main'])};opacity:.75">{L['short']}</div>
  <div style="font-family:Anton;font-size:{200 if len(str(L['score'])) < 3 else 170}px;line-height:1;color:{D.on_light(L['main'])};opacity:.6">{L['score']}</div></div></div>
{D.league_bar(g)}</div>"""


NEW_STYLES = [(k, globals()[k]) for k in ("split", "stack", "scorebug", "bracket", "stamp", "magazine", "gradient", "pixel",
                                          "court", "receipt", "neon", "tape", "outline", "bauhaus", "fighter", "typo")]
