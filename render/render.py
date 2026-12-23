"""
Render Instagram carousel slides (1080x1350 PNG) from the scraper's normalized JSON.

  python render.py ../out_27560.json out/

Every number on a slide comes from the JSON. Art is optional: put a background
image at art/<team_key>_win.png (or _loss.png / matchup.png) and it is used
behind the score; otherwise a generated team-colour background is drawn.
"""
import json, sys, os, base64, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tpbl"))
import narrative
import naming
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).parent
FONTS = HERE / "node_modules/@fontsource"

TEAM_STYLE = {  # short name, FIELD (the team's colour areas), INK (its name/numbers on dark pages)
    # Both come from the team's own official colours (Wikipedia team colours; PLG logos sampled from
    # pleagueofficial.com, tools/team_colours.py; TPVL primaries from tpvl.tw). INK is the palette colour
    # that reads on #0a0a0d (WCAG >= 4.5): never a made-up tint. Checked 2026-12.
    # TPBL: field colours are the ones TPBL itself gives each team on its official graphics
    # (2025-26 opening-games artwork, sampled); ink from the same family where the field is too dark
    "mars":     ("戰神",   "#bc0809", "#ef3a4f"),   # red, black, white
    "dea":      ("特攻",   "#d0a410", "#d0a410"),   # gold (league artwork), dark blue
    "kings":    ("國王",   "#cbc00f", "#cbc00f"),   # yellow, black, white
    "leopards": ("雲豹",   "#06774b", "#22b06c"),   # deep green, yellow, purple
    "lioneers": ("攻城獅", "#551ece", "#a77be0"),   # violet, black, blue
    "dreamers": ("夢想家", "#70bd0d", "#70bd0d"),   # green, black, white, gray
    "aquas":    ("海神",   "#0b65cd", "#3aa0ff"),   # blue, deep indigo, green
    # PLG (colours sampled from the official logos)
    "braves":     ("勇士",   "#07254b", "#1aa6e0"),   # navy, aqua (#008dc3), white
    "pilots":     ("領航猿", "#de5510", "#ff7a33"),   # orange, navy (#151455), white
    "ghosthawks": ("獵鷹",   "#b01b2f", "#d6b48c"),   # red, black, tan (#b5977e)
    "ark":        ("方舟",   "#141414", "#2cc391"),   # black, green (#24ac82), white
    # TPVL: primaries as the league sets them on tpvl.tw (match pages override these when present)
    "eastpower":  ("伊斯特", "#d84800", "#ff7a2e"),
    "tyleopards": ("雲豹",   "#e698af", "#f2a7bf"),
    "engineers":  ("工程師", "#180030", "#b46ad0"),   # deep purple + its purple (#904890)
    "winstreak":  ("連莊",   "#00a860", "#1fd17f"),
    "skyhawks":   ("天鷹",   "#1878c0", "#4aa8f0"),
}

# Each team's colour combination (stripes and bands), field colour first
TEAM_PALETTE = {
    "mars":     ["#bc0809", "#141414", "#ffffff"],   # red / black / white
    "dea":      ["#d0a410", "#12307e"],              # gold / dark blue
    "kings":    ["#cbc00f", "#141414", "#ffffff"],   # yellow / black / white
    "leopards": ["#06774b", "#f2c230", "#6a3fa0"],   # deep green / yellow / purple
    "lioneers": ["#551ece", "#141414", "#2f6fd6"],   # violet / black / blue
    "dreamers": ["#70bd0d", "#141414", "#8c8c8c"],   # green / black / gray
    "aquas":    ["#0b65cd", "#1b2350", "#2fb38f"],   # blue / deep indigo / green
    "braves":     ["#07254b", "#008dc3", "#ffffff"],   # navy / aqua / white
    "pilots":     ["#de5510", "#151455", "#ffffff"],   # orange / navy / white
    "ghosthawks": ["#b01b2f", "#160f0e", "#b5977e"],   # red / black / tan
    "ark":        ["#141414", "#24ac82", "#ffffff"],   # black / green / white
    "eastpower":  ["#d84800", "#141414", "#f2f2f2"],   # orange / black / white
    "tyleopards": ["#e698af", "#303030", "#f2f2f2"],   # pink / charcoal / white
    "engineers":  ["#180030", "#904890", "#f2f2f2"],   # deep purple / purple / white
    "winstreak":  ["#00a860", "#001860", "#ffffff"],   # green / navy / white
    "skyhawks":   ["#1878c0", "#0a1f44"],              # blue / navy
}


# Second way to tell teams apart besides colour: each team's texture inside its colour areas.
PATTERNS = {   # name: (background-image, background-size); subtle overlays so text on top stays readable
    "spots":   ("radial-gradient(ellipse 14px 10px at 30% 30%,rgba(0,0,0,.26) 60%,transparent 62%),"
                "radial-gradient(ellipse 10px 8px at 75% 70%,rgba(0,0,0,.26) 60%,transparent 62%)", "64px 52px"),
    "waves":   ("repeating-radial-gradient(circle at 50% 120%,transparent 0 14px,rgba(255,255,255,.16) 14px 18px)", "80px 40px"),
    "chevron": ("repeating-linear-gradient(45deg,rgba(0,0,0,.16) 0 12px,transparent 12px 24px),"
                "repeating-linear-gradient(-45deg,rgba(0,0,0,.16) 0 12px,transparent 12px 24px)", "34px 34px"),
    "stripes": ("repeating-linear-gradient(-30deg,rgba(255,255,255,.14) 0 10px,transparent 10px 30px)", "auto"),
    "dots":    ("radial-gradient(rgba(255,255,255,.22) 3px,transparent 4px)", "24px 24px"),
    "grid":    ("linear-gradient(rgba(0,0,0,.18) 2px,transparent 2px),linear-gradient(90deg,rgba(0,0,0,.18) 2px,transparent 2px)", "30px 30px"),
    "stars":   ("radial-gradient(rgba(255,255,255,.45) 2px,transparent 3px),radial-gradient(rgba(255,255,255,.28) 1.5px,transparent 2.5px)", "50px 50px,31px 31px"),
}
TEAM_PATTERN = {
    "mars": "stripes", "dea": "chevron", "kings": "grid", "leopards": "spots", "lioneers": "grid", "dreamers": "stars",
    "aquas": "waves", "braves": "chevron", "pilots": "dots", "ghosthawks": "stripes", "ark": "waves",
    "eastpower": "stripes", "tyleopards": "spots", "engineers": "grid", "winstreak": "dots", "skyhawks": "chevron",
}


def team_pattern(key):
    """CSS (background-image + size) of a team's texture; teams without one get a stable pick."""
    name = TEAM_PATTERN.get(key) or sorted(PATTERNS)[sum(map(ord, str(key))) % len(PATTERNS)]
    img, size = PATTERNS[name]
    return f"background-image:{img};background-size:{size};"


def team_badge(key, name, field, size=None):
    """The team name styled as the team's mark: field colour, a rim in its second palette colour and its
    texture inside, readable text on top. Used wherever a team name sits as a label (no extra icon)."""
    pal = TEAM_PALETTE.get(key, [])
    rim = next((c for c in pal[1:] if not _close(c, field, 40)), None) or ("#ffffff" if _lum(field) < .35 else "#141414")
    fs = f"font-size:{size}px;" if size else ""
    return (f'<span data-badge="{key}" style="display:inline-block;background:{field};{team_pattern(key)}color:{_ink(field)};'
            f'box-shadow:inset 0 0 0 4px {rim};padding:4px 18px;border-radius:10px;font-weight:900;vertical-align:middle;{fs}">{name}</span>')


def monogram(key, name, field, size=56):
    """A team's monogram: the first character of its name on its field colour, rimmed with its
    second palette colour (or a lighter/darker field when it has none)."""
    pal = TEAM_PALETTE.get(key, [])
    rim = next((c for c in pal[1:] if not _close(c, field, 40)), None) or ("#ffffff" if _lum(field) < .35 else "#141414")
    return (f'<span data-mono="{key}" style="display:inline-flex;align-items:center;justify-content:center;width:{size}px;height:{size}px;'
            f'border-radius:{size // 5}px;background:{field};color:{_ink(field)};box-shadow:inset 0 0 0 {max(3, size // 14)}px {rim};'
            f'font-size:{int(size * .62)}px;font-weight:900;line-height:1;vertical-align:middle;margin-right:10px">{name[0]}</span>')


def font_face(name, path, weight):
    data = base64.b64encode(path.read_bytes()).decode()
    return f"@font-face{{font-family:'{name}';src:url(data:font/woff2;base64,{data}) format('woff2');font-weight:{weight}}}"


CSS = (
    font_face("Anton", FONTS / "anton/files/anton-latin-400-normal.woff2", 400)
    + font_face("Chakra", FONTS / "chakra-petch/files/chakra-petch-latin-700-normal.woff2", 700)
    + """
*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1350px;overflow:hidden;background:#0a0a0d;color:#fff;
 font-family:'Noto Sans CJK TC','Noto Sans CJK SC',sans-serif}
.slide{position:relative;width:1080px;height:1350px;overflow:hidden}
.bg{position:absolute;inset:0}
.streaks{position:absolute;inset:-200px;transform:rotate(-24deg);opacity:.16;
 background:repeating-linear-gradient(90deg,#fff 0 2px,transparent 2px 46px)}
.grain{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 30%,transparent 30%,rgba(0,0,0,.75) 100%)}
.ghost{position:absolute;font-family:Anton;color:transparent;-webkit-text-stroke:3px rgba(255,255,255,.13);
 line-height:.8;letter-spacing:-4px;white-space:nowrap}
.top{position:absolute;top:56px;left:64px;right:64px;display:flex;justify-content:space-between;
 font-family:Chakra;font-size:28px;letter-spacing:4px;text-transform:uppercase}
.pill{background:#fff;color:#0a0a0d;padding:6px 18px;font-weight:700}
.foot{position:absolute;bottom:48px;left:64px;right:64px;display:flex;justify-content:space-between;
 font-size:24px;color:rgba(255,255,255,.7);border-top:2px solid rgba(255,255,255,.25);padding-top:20px}
.brand{font-family:Chakra;letter-spacing:3px;color:#fff}
.anton{font-family:Anton}
"""
)


def fit(text, max_px, width=950):
    """Font size so a headline stays on one line (CJK ~1em wide, ASCII ~0.55em)."""
    units = sum(0.55 if ord(c) < 128 else 1 for c in text)
    return int(min(max_px, width / max(units, 1)))


def team_bg(left, right):
    return f"""<div class="bg" style="background:linear-gradient(115deg,{left} 0 49.8%,#0a0a0d 50%,{right} 50.2%)"></div>
<div class="bg" style="background:linear-gradient(180deg,rgba(0,0,0,0) 40%,rgba(10,10,13,.92) 72%)"></div>
<div class="streaks"></div><div class="grain"></div>"""


def art_bg(path):
    data = base64.b64encode(pathlib.Path(path).read_bytes()).decode()
    return f"""<div class="bg" style="background:url(data:image/png;base64,{data}) center/cover"></div>
<div class="bg" style="background:linear-gradient(180deg,rgba(0,0,0,.15) 30%,rgba(10,10,13,.95) 70%)"></div>"""


def _lighten(hex_colour, amount=0.55):
    h = (hex_colour or "#888888").lstrip("#")
    rgb = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{int(c + (255 - c) * amount):02x}" for c in rgb)


def short(r, side):
    t = r[side]
    if t["key"] in TEAM_STYLE:
        name, main, acc = TEAM_STYLE[t["key"]]
        if r.get("league") == "tpvl" and t.get("color") and t["color"].lower() != main:
            main, acc = t["color"], _lighten(t["color"])       # the league changed a team colour: follow it
        return name, main, acc
    colour = t.get("color") or "#444444"            # e.g. TVL: the jersey colour listed for the match
    return (t.get("short") or t["name"], colour, _lighten(colour))


def _lum(hex_colour):
    h = hex_colour.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


DARK_BG = "#0a0a0d"


def contrast(a, b=DARK_BG):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def visible(hex_colour, need=3.5):
    """The team colour, lightened just enough to stand out on the dark inner pages (WCAG contrast >= need).
    Bright colours come back unchanged; near-black ones (工程師 #180030) get lifted towards their own tint."""
    c = hex_colour or "#888888"
    for step in range(0, 21):
        out = _lighten(c, step / 20)
        if contrast(out) >= need:
            return out
    return "#ffffff"


def hue(main, ink):
    """One colour per team on a dark page: its field colour if that reads on #0a0a0d (contrast >= 4.5),
    otherwise its ink. 雲豹 stays green, 國王 becomes yellow, 戰神 a brighter red."""
    return main if contrast(main) >= 4.5 else ink


def _close(a, b, limit=90):
    """Two colours a viewer would not tell apart at a glance (RGB distance). Two real colours whose hues
    are 35 degrees or more apart (雲豹 pink vs 工程師 purple) are told apart even when the distance is small."""
    import colorsys
    ha, hb = a.lstrip("#"), b.lstrip("#")
    ra, rb = [[int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)] for h in (ha, hb)]
    (h1, s1, v1), (h2, s2, v2) = colorsys.rgb_to_hsv(*ra), colorsys.rgb_to_hsv(*rb)
    if min(s1, s2) >= .25 and min(v1, v2) >= .2 and min(abs(h1 - h2), 1 - abs(h1 - h2)) * 360 >= 35:
        return False
    return sum((x - y) ** 2 for x, y in zip(ra, rb)) ** .5 * 255 < limit


def _neutral(c):
    """Black, white or grey: carries no team identity on its own."""
    import colorsys
    c = c.lstrip("#")
    h, sat, v = colorsys.rgb_to_hsv(*[int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    return sat < .25 or v < .2


def team_colours(r):
    """{side: (name, field, hue)} for both teams of a game. hue is the one colour a team shows on dark
    pages (render.hue). When the two teams would look alike (戰神 vs 獵鷹 reds, 國王 vs 特攻 golds,
    two blacks), the away team switches to another colour of its own palette, like an away kit:
    first for its field, then for its hue (white is allowed there).
    A team whose main colour is black/white/grey (方舟's black) shows its first real palette colour instead,
    and a switched away kit prefers a real colour too, so every team is recognisable by colour."""
    out = {}
    for side in ("away", "home"):
        name, main, acc = short(r, side)
        if _neutral(main):
            main = next((c for c in TEAM_PALETTE.get(r[side].get("key"), []) + [acc] if not _neutral(c)), main)
        curated = r[side].get("key") in TEAM_STYLE
        ink = acc if curated and contrast(acc) >= 4.5 else visible(acc, 4.5)
        if _neutral(ink) and not _neutral(main):
            ink = visible(main, 4.5)          # 台電's grey ink: show its navy, lifted, instead
        out[side] = [name, main, hue(main, ink)]
    pal = TEAM_PALETTE.get(r["away"].get("key"), [])
    home = out["home"]
    if _close(out["away"][1], home[1]):
        free = [c for c in pal if not _close(c, home[1]) and not _close(c, "#ffffff")]
        alt = next((c for c in free if not _neutral(c)), None) or next(iter(free), None)
        if alt:
            out["away"][1] = alt
    if _close(out["away"][2], home[2]):
        ok = [c for c in pal + [_lighten(c, .4) for c in pal] if contrast(c) >= 3 and not _close(c, home[2])]
        alt = next((c for c in ok if not _neutral(c)), None) or next(iter(ok), "#ffffff")   # a real colour before white
        out["away"][2] = alt
    return {k: tuple(v) for k, v in out.items()}


def short_dark(r, side):
    """short() for the dark inner pages: (name, colour, colour), the team's one colour on #0a0a0d,
    after the away-kit rule (team_colours)."""
    name, field, one = team_colours(r)[side]
    return name, one, one, r[side].get("key"), field


# league colours for the standings slide (base, accent), sampled from each league's own site/artwork
LEAGUE_THEME = {
    "tpbl": ("#0b1c33", "#8fb0d8"),        # TPBL site: deep navy, light-blue accent
    "plg": ("#141414", "#f0d848"),         # PLG 2026-27 key visual: black + yellow
    "tpvl": ("#005036", "#7fe0b8"),        # TPVL site theme colour: dark green, mint accent
    "tvl-men": ("#18407a", "#e8f0ff"),     # TVL site theme colour: navy blue, white accent
    "tvl-women": ("#18407a", "#e8f0ff"),
}
LEAGUE_BADGE = {"tpbl": "TPBL", "plg": "PLG", "tpvl": "TPVL", "tvl-men": "企業聯賽 男子組", "tvl-women": "企業聯賽 女子組"}


def league_tab(league, date):
    """The league marker on every page of a post: a tab hanging from the top edge at the right, with the
    league name and the game date. Same place and look on covers and inner pages, so a post's league
    reads at a glance in the feed and in the grid. Filled with the league accent; a near-white accent
    (企業聯賽) would vanish on light covers, so that league's tab is its navy with white text."""
    base, acc = LEAGUE_THEME.get(league, ("#222222", "#ffffff"))
    bg, ink = (base, "#ffffff") if _lum(acc) > 0.7 else (acc, base)
    name, _, group = LEAGUE_BADGE.get(league, league.upper()).partition(" ")   # 企業聯賽 / 女子組
    latin = name.isascii()
    font = "font-family:Chakra;font-weight:700;letter-spacing:4px" if latin else "font-family:'Noto Sans CJK TC';font-weight:900;letter-spacing:2px"
    if date.count(".") == 2:                       # 2026.12.20 -> 12/20 (the year adds width, not information)
        _, m, d = date.split(".")
        date = f"{int(m)}/{int(d)}"
    second = f"{group} {date}" if group else date
    return f"""<div data-league-tab="{league}" style="position:absolute;top:0;right:64px;z-index:31;background:{bg};color:{ink};
 padding:28px 24px 16px;border-radius:0 0 18px 18px;text-align:center;line-height:1;box-shadow:0 8px 24px rgba(0,0,0,.28)">
 <div style="{font};font-size:{44 if latin else 38}px;white-space:nowrap">{name}</div>
 <div style="font-family:Chakra,'Noto Sans CJK TC';font-size:30px;margin-top:10px;opacity:.85;white-space:nowrap">{second}</div></div>"""


def league_frame(r, big=False):
    """Inner pages: the league tab (see league_tab)."""
    return league_tab(r.get("league", "tpbl"), r["date"].replace("-", "."))



def header(r, label, cover=False):
    return f"""<div class="top"><span class="pill">{label}</span></div>"""   # league + date: league_frame()


def footer(r, cover=False):
    if not cover:
        return """<div class="brand" style="position:absolute;bottom:56px;right:64px;font-size:22px;opacity:.55">@pro_sport.taiwan</div>"""
    att = f" · 觀眾 {r['attendance']:,} 人" if r.get("attendance") else ""
    return f"""<div class="foot"><span>{r['venue']}{att}</span>
<span class="brand">@pro_sport.taiwan　{'滑看數據' if r.get('sport') == 'volleyball' else '滑看半場與數據'} →</span></div>"""


def _ink(hex_colour):
    """Readable text colour on top of a team colour (TVL jerseys can be white or yellow)."""
    h = (hex_colour or "#444444").lstrip("#")
    r_, g_, b_ = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#111111" if 0.299 * r_ + 0.587 * g_ + 0.114 * b_ > 165 else "#ffffff"


def board_cover(r):
    """企業聯賽 cover: league-blue page, full-width team bands with the set count in a white box,
    and every set as a tile below. Deliberately unlike the diagonal TPVL cover."""
    base, acc = LEAGUE_THEME.get(r.get("league"), ("#18407a", "#e8f0ff"))
    head, sub = narrative.cover_headline(r)
    win = "away" if r["away_score"] > r["home_score"] else "home"
    bands = ""
    for side in ("away", "home"):
        st = short(r, side)
        won = side == win
        bands += f"""<div style="display:flex;align-items:center;justify-content:space-between;height:190px;padding:0 64px;
 background:{st[1]};color:{_ink(st[1])};border-top:4px solid rgba(255,255,255,.55);border-bottom:4px solid rgba(255,255,255,.55);
 {'' if won else 'filter:saturate(.55) brightness(.8)'}">
 <div style="font-size:112px;font-weight:900;white-space:nowrap">{st[0]}{'<span style="font-size:40px;margin-left:22px;vertical-align:middle">▲ 勝</span>' if won else ''}</div>
 <div class="anton" style="width:150px;height:150px;background:{'#fff' if won else 'rgba(255,255,255,.35)'};color:#0a0a0d;font-size:130px;
  line-height:150px;text-align:center;border-radius:10px">{r[side + '_score']}</div></div>"""
    tiles = ""
    for p in r["periods"]:
        w = "away" if p["away_pts"] > p["home_pts"] else "home"
        wc = short(r, w)[1]
        tiles += f"""<div style="flex:1;background:rgba(0,0,0,.28);border-top:10px solid {wc};padding:18px 0 22px;text-align:center">
 <div style="font-family:Chakra;font-size:26px;color:rgba(255,255,255,.65)">SET {p['period']}</div>
 <div class="anton" style="font-size:68px;line-height:1.1">{p['away_pts']}<span style="opacity:.4">-</span>{p['home_pts']}</div></div>"""
    att = f" · 觀眾 {r['attendance']:,} 人" if r.get("attendance") else ""
    return f"""<div class="slide" style="background:{base}">
<div class="bg" style="background:repeating-linear-gradient(90deg,rgba(255,255,255,.045) 0 2px,transparent 2px 90px),
 repeating-linear-gradient(0deg,rgba(255,255,255,.045) 0 2px,transparent 2px 90px)"></div>
<div class="grain"></div>
{header(r, 'Final', cover=True)}
<div style="position:absolute;left:64px;right:64px;top:160px">
 <div style="font-size:{fit(head, 100)}px;font-weight:900;line-height:1.15;white-space:nowrap">{head}</div>
 <div style="font-size:{fit(sub, 36)}px;white-space:nowrap;margin-top:16px;color:{acc};opacity:.9">{sub}</div></div>
<div style="position:absolute;left:0;right:0;top:420px;display:flex;flex-direction:column;gap:18px">{bands}</div>
<div style="position:absolute;left:64px;right:64px;top:880px;font-size:26px;color:rgba(255,255,255,.7);margin-bottom:10px">各局比分　<span style="font-size:22px;opacity:.75">（{short(r, 'away')[0]} - {short(r, 'home')[0]}）</span></div>
<div style="position:absolute;left:64px;right:64px;top:930px;display:flex;gap:14px">{tiles}</div>
{footer(r, cover=True)}</div>"""


def score_row(name, score, color, win):
    op = "1" if win else ".45"
    return f"""<div style="display:flex;align-items:center;justify-content:space-between;opacity:{op}">
<div style="display:flex;align-items:center;gap:24px">
 <div style="width:20px;height:136px;background:{color}"></div>
 <div style="font-size:122px;font-weight:900;letter-spacing:2px;white-space:nowrap">{name}</div></div>
<div class="anton" style="font-size:210px;line-height:1">{score}</div></div>"""


def cover(r, art=None):
    a, h = short(r, "away"), short(r, "home")
    aw = r["away_score"] > r["home_score"]
    head, sub = narrative.cover_headline(r)
    bg = art_bg(art) if art else team_bg(a[1], h[1])
    rows = ""
    for side, st in (("away", a), ("home", h)):
        cells = "".join(f"<td>{p[side + '_pts']}</td>" for p in r["periods"])
        rows += f"<tr><td style='text-align:left;color:{st[2]};font-weight:900'>{st[0]}</td>{cells}<td class='anton' style='font-size:40px'>{r[side + '_score']}</td></tr>"
    heads = "".join(f"<td>{p['label']}</td>" for p in r["periods"])
    return f"""<div class="slide">{bg}
<div class="ghost" style="font-size:420px;top:150px;left:-30px">FINAL</div>
{header(r, 'Final', cover=True)}
<div style="position:absolute;left:64px;right:64px;top:170px">
 <div style="font-size:{fit(head, 104)}px;font-weight:900;line-height:1.15;white-space:nowrap;text-shadow:0 4px 24px rgba(0,0,0,.5)">{head}</div>
 <div style="font-size:{fit(sub, 36)}px;white-space:nowrap;margin-top:18px;color:rgba(255,255,255,.85)">{sub}</div></div>
<div style="position:absolute;left:64px;right:64px;top:560px;display:flex;flex-direction:column;gap:8px">
{score_row(a[0], r['away_score'], a[1], aw)}
{score_row(h[0], r['home_score'], h[1], not aw)}
</div>
<table style="position:absolute;left:64px;right:64px;bottom:130px;width:952px;font-size:32px;text-align:center;border-collapse:collapse">
<tr style="color:rgba(255,255,255,.55);font-family:Chakra;font-size:24px"><td></td>{heads}<td>T</td></tr>{rows}</table>
{footer(r, cover=True)}</div>"""


def quarter(r, i):
    p = r["periods"][i]
    a, h = short(r, "away"), short(r, "home")
    ap, hp = p["away_pts"], p["home_pts"]
    head, sub, accent = narrative.period_headline(r, i)
    col, light = short(r, accent)[1], short(r, accent)[2]
    tops = [(short(r, s), t) for s in ("away", "home") for t in p["top_scorers"][s][:1]]
    star = max(tops, key=lambda x: x[1]["pts"]) if tops else None
    star_html = ""
    if star:
        st, t = star
        star_html = f"""<div>
<div style="font-size:32px;font-weight:700;color:{st[2]};border-top:2px solid rgba(255,255,255,.2);padding-top:22px;margin-bottom:14px">本節得分王</div>
<div style="display:flex;align-items:flex-end;gap:32px">
<div style="display:flex;align-items:baseline;color:{st[2]}"><span class="anton" style="font-size:170px;line-height:.85">{t['pts']}</span><span style="font-size:56px;font-weight:900;margin-left:8px">分</span></div>
<div style="padding-bottom:10px"><div style="font-size:72px;font-weight:900;line-height:1.1">{t['name']}</div>
<div style="font-size:28px;color:rgba(255,255,255,.6);margin-top:4px">{st[0]} · 背號 {t['number']}</div></div></div></div>"""
    lab = "font-size:34px;font-weight:700;color:rgba(255,255,255,.6);margin-bottom:14px"
    total_html = "" if i == 0 else f"""<div style="border-left:2px solid rgba(255,255,255,.25);padding-left:40px">
    <div style="{lab}">{period_total_label(r, i)}</div>
    <div class="anton" style="font-size:150px;line-height:.9;color:rgba(255,255,255,.92)">{p['away_total']}<span style="opacity:.3"> : </span>{p['home_total']}</div></div>"""
    return f"""<div class="slide">
<div class="bg" style="background:{split_glow(r, i)}"></div>
<div class="streaks"></div><div class="grain"></div>
<div class="ghost" style="font-size:760px;top:40px;right:-40px">{p['label']}</div>
{header(r, p['label'].replace('S', 'SET ') if r.get('sport') == 'volleyball' else p['label'])}
<div style="position:absolute;left:64px;right:64px;top:170px;bottom:110px;display:flex;flex-direction:column">
 <div>
  <div style="font-size:{fit(head, 100)}px;font-weight:900;line-height:1.12;white-space:nowrap">{head}</div>
  <div style="font-size:{fit(sub, 40)}px;white-space:nowrap;margin-top:20px;color:{light};font-weight:700">{sub}</div></div>
 <div style="flex:1;display:flex;align-items:center">
  <div style="display:flex;gap:48px;align-items:flex-start">
   <div><div style="{lab}">{narrative.zh_period(p['label'])}比分</div>
    <div class="anton" style="font-size:150px;line-height:.9"><span style="color:{a[2]}">{ap}</span><span style="opacity:.3"> : </span><span style="color:{h[2]}">{hp}</span></div>
    <div style="font-size:30px;margin-top:10px"><span style="color:{a[2]}">{a[0]}</span>　<span style="color:{h[2]}">{h[0]}</span></div></div>
   {total_html}
  </div></div>
 {star_html}
</div>
{footer(r)}</div>"""


def volley_sets(r):
    """All sets on one slide: score, set count after it, and that set's headline + subline."""
    W = "away" if r["away_score"] > r["home_score"] else "home"
    A, H = short(r, "away"), short(r, "home")
    plan = r.get("_plan", {}).get("periods", [])
    rows = ""
    for i, p in enumerate(r["periods"]):
        win = "away" if p["away_pts"] > p["home_pts"] else "home"
        wc = short(r, win)
        head, sub = (plan[i][0], plan[i][1]) if i < len(plan) else ("", "")
        label = "決勝局" if p["label"] == "S5" else f"第{'一二三四'[i]}局"
        a_style = f"color:{A[2]}" if win == "away" else "color:rgba(255,255,255,.45)"
        h_style = f"color:{H[2]}" if win == "home" else "color:rgba(255,255,255,.45)"
        pad = {3: 52, 4: 34}.get(len(r["periods"]), 22)
        rows += f"""<div style="display:flex;align-items:center;gap:30px;padding:{pad}px 0;border-top:2px solid rgba(255,255,255,.12)">
<div style="width:250px;flex:0 0 250px">
 <div style="font-size:28px;color:rgba(255,255,255,.6);font-weight:700">{label}<span style="margin-left:12px;font-family:Chakra">{p['away_total']}–{p['home_total']}</span></div>
 <div class="anton" style="font-size:86px;line-height:1"><span style="{a_style}">{p['away_pts']}</span><span style="color:rgba(255,255,255,.3)">:</span><span style="{h_style}">{p['home_pts']}</span></div></div>
<div style="flex:1;border-left:8px solid {wc[1]};padding-left:24px">
 <div style="font-size:{fit(head, 46, 620)}px;font-weight:900;white-space:nowrap">{head}</div>
 <div style="font-size:{fit(sub, 28, 620)}px;color:rgba(255,255,255,.72);margin-top:6px;white-space:nowrap">{sub}</div></div></div>"""
    return f"""<div class="slide">
<div class="bg" style="background:radial-gradient(circle at 85% 5%,{short(r, W)[1]} 0,transparent 55%),#0a0a0d"></div>
<div class="streaks"></div><div class="grain"></div>
{header(r, 'Sets')}
<div style="position:absolute;left:64px;right:64px;top:150px">
<div style="display:flex;align-items:baseline;justify-content:space-between">
 <div style="font-size:68px;font-weight:900">逐局戰況</div>
 <div style="font-size:30px;font-weight:700"><span style="color:{A[2]}">{A[0]}</span>　vs　<span style="color:{H[2]}">{H[0]}</span></div></div>
<div style="margin-top:24px">{rows}</div></div>
{footer(r)}</div>"""


def volley_stats(r):
    """Team comparison (how each side scored) + each team's top three players."""
    A, H = short(r, "away"), short(r, "home")
    tot = {s: sum(p[f"{s}_pts"] for p in r["periods"]) for s in ("away", "home")}
    agg = {s: {k: sum(x.get(k, 0) for x in r["box"].get(s, [])) for k in ("attack", "block", "ace", "points")} for s in ("away", "home")}
    for s in ("away", "home"):
        agg[s]["gift"] = max(0, tot[s] - agg[s]["points"])        # points from the opponent's errors
    rows = ""
    for k, lab in (("attack", "攻擊得分"), ("block", "攔網得分"), ("ace", "發球得分"), ("gift", "對手失誤")):
        a, h = agg["away"][k], agg["home"][k]
        m = max(a, h, 1)
        rows += f"""<div style="display:flex;align-items:center;gap:16px;margin-top:14px">
<span class="anton" style="width:80px;text-align:right;font-size:46px;color:{A[2]}">{a}</span>
<div style="flex:1;display:flex;justify-content:flex-end"><div style="height:22px;width:{a / m * 100:.0f}%;background:{A[1]};border-radius:11px 0 0 11px"></div></div>
<span style="width:170px;text-align:center;font-size:28px;font-weight:700">{lab}</span>
<div style="flex:1"><div style="height:22px;width:{h / m * 100:.0f}%;background:{H[1]};border-radius:0 11px 11px 0"></div></div>
<span class="anton" style="width:80px;font-size:46px;color:{H[2]}">{h}</span></div>"""
    cols = ""
    for s in ("away", "home"):
        st = short(r, s)
        ps = ""
        for x in sorted(r["box"].get(s, []), key=lambda x: -x["points"])[:3]:
            eff = ""
            if x.get("attack_attempts"):
                eff = f"　攻擊成功率 {x['attack'] / x['attack_attempts'] * 100:.0f}%"
            ps += f"""<div style="margin-top:22px;display:flex;gap:18px;align-items:baseline">
<span class="anton" style="font-size:70px;line-height:.9;color:{st[2]};width:100px;text-align:right">{x['points']}</span>
<div><div style="font-size:36px;font-weight:900;white-space:nowrap">{x['name']}<span style="font-size:22px;color:rgba(255,255,255,.5);font-weight:400">　#{x['number']}</span></div>
<div style="font-size:22px;color:rgba(255,255,255,.72);white-space:nowrap">攻{x['attack']} 攔{x['block']} 發{x['ace']}{eff}</div></div></div>"""
        cols += f"""<div style="flex:1"><div style="font-size:34px;font-weight:900;color:{st[2]};border-bottom:3px solid {st[1]};padding-bottom:8px">{st[0]}</div>{ps}</div>"""
    return f"""<div class="slide">
<div class="bg" style="background:linear-gradient(135deg,{A[1]}55 0,transparent 40%,transparent 60%,{H[1]}55 100%),#0a0a0d"></div>
<div class="streaks"></div><div class="grain"></div>
{header(r, 'Stats')}
<div style="position:absolute;left:64px;right:64px;top:150px">
<div style="font-size:68px;font-weight:900">數據對比</div>
<div style="font-size:26px;color:rgba(255,255,255,.6);margin-top:6px">全場得分來源（{A[0]} {tot['away']} 分・{H[0]} {tot['home']} 分）</div>
{rows}
<div style="font-size:40px;font-weight:900;margin-top:46px">得分王</div>
<div style="display:flex;gap:40px">{cols}</div></div>
{footer(r)}</div>"""


def half_slide(r, idx, title, tag):
    """Two (or more, with overtime) quarters on one page: score, headline + subline, top scorer each."""
    A, H = short(r, "away"), short(r, "home")
    last = idx[-1]
    p_end = r["periods"][last]
    lead = "away" if p_end["away_total"] > p_end["home_total"] else ("home" if p_end["home_total"] > p_end["away_total"] else None)
    bg = short(r, lead)[1] if lead else "#555"
    compact = len(idx) > 2
    blocks = ""
    for i in idx:
        p = r["periods"][i]
        head, sub, accent = narrative.period_headline(r, i)
        ac = short(r, accent)
        win = "away" if p["away_pts"] > p["home_pts"] else ("home" if p["home_pts"] > p["away_pts"] else None)
        tops = [(s_, t) for s_ in ("away", "home") for t in p["top_scorers"][s_][:1]]
        star = max(tops, key=lambda x: x[1]["pts"]) if tops else None
        star_html = (f'<div style="font-size:24px;color:rgba(255,255,255,.7);margin-top:10px">本節得分王　'
                     f'<b style="color:{short(r, star[0])[2]};font-size:30px">{star[1]["name"]} {star[1]["pts"]} 分</b></div>') if star else ""
        sc = lambda s_: f"color:{short(r, s_)[2]}" if win == s_ else "color:rgba(255,255,255,.5)"  # noqa: E731
        blocks += f"""<div style="display:flex;gap:30px;align-items:center;padding:{18 if compact else 34}px 0;border-top:2px solid rgba(255,255,255,.14)">
<div style="width:250px;flex:0 0 250px">
 <div style="font-size:30px;font-weight:700;color:rgba(255,255,255,.65)">{narrative.zh_period(p['label'])}</div>
 <div class="anton" style="font-size:{80 if compact else 104}px;line-height:1"><span style="{sc('away')}">{p['away_pts']}</span><span style="color:rgba(255,255,255,.3)">:</span><span style="{sc('home')}">{p['home_pts']}</span></div></div>
<div style="flex:1;border-left:8px solid {ac[1]};padding-left:26px">
 <div style="font-size:{fit(head, 52 if not compact else 44, 600)}px;font-weight:900;white-space:nowrap">{head}</div>
 <div style="font-size:{fit(sub, 28, 600)}px;color:{ac[2]};margin-top:8px;white-space:nowrap">{sub}</div>{star_html}</div></div>"""
    return f"""<div class="slide">
<div class="bg" style="background:radial-gradient(circle at 90% 0%,{bg} 0,transparent 60%),#0a0a0d"></div>
<div class="streaks"></div><div class="grain"></div>
{header(r, tag)}
<div style="position:absolute;left:64px;right:64px;top:150px">
<div style="display:flex;align-items:baseline;justify-content:space-between">
 <div style="font-size:72px;font-weight:900">{title}</div>
 <div style="text-align:right"><div style="font-size:24px;color:rgba(255,255,255,.6)">{'半場' if last == 1 else '終場'}比分</div>
 <div class="anton" style="font-size:64px;line-height:1"><span style="color:{A[2]}">{p_end['away_total']}</span><span style="color:rgba(255,255,255,.35)"> : </span><span style="color:{H[2]}">{p_end['home_total']}</span></div></div></div>
<div style="display:flex;justify-content:flex-end;gap:26px;font-size:24px;margin:4px 0 10px"><span style="color:{A[2]}">{A[0]}</span><span style="color:{H[2]}">{H[0]}</span></div>
{blocks}</div>
{footer(r)}</div>"""


def _ma(v):
    try:
        m, a = str(v).split("/")
        return int(m), int(a)
    except ValueError:
        return 0, 0


def basket_stats(r):
    """Team comparison + each team's top three players (points, rebounds, assists, shooting)."""
    A, H = short(r, "away"), short(r, "home")
    T = r.get("team_stats") or {}
    ta, th = T.get("away") or {}, T.get("home") or {}

    def pct(t, k):
        m, a = _ma(t.get(k))
        return (m / a * 100 if a else 0), f"{m}/{a}"
    items = [("投籃命中率", *[pct(t, "field_goals") for t in (ta, th)], True),
             ("三分命中率", *[pct(t, "three_pointers") for t in (ta, th)], True),
             ("罰球命中率", *[pct(t, "free_throws") for t in (ta, th)], True)]
    for k, lab in (("rebounds", "籃板"), ("assists", "助攻"), ("steals", "抄截"), ("blocks", "阻攻"), ("turnovers", "失誤"),
                   ("points_in_paint", "禁區得分"), ("fast_break_points", "快攻得分"), ("second_chance_points", "二波得分")):
        if k in ta and k in th:
            items.append((lab, (ta[k], ""), (th[k], ""), False))
    rows = ""
    for lab, (a, ad), (h, hd), is_pct in items:
        m = max(a, h, 1)
        fa = f"{a:.0f}%" if is_pct else f"{a}"
        fh = f"{h:.0f}%" if is_pct else f"{h}"
        rows += f"""<div style="display:flex;align-items:center;gap:14px;margin-top:4px">
<span style="width:150px;text-align:right"><b class="anton" style="font-size:38px;color:{A[2]}">{fa}</b><span style="font-size:18px;color:rgba(255,255,255,.5)"> {ad}</span></span>
<div style="flex:1;display:flex;justify-content:flex-end"><div style="height:16px;width:{a / m * 100:.0f}%;background:{A[1]};border-radius:8px 0 0 8px"></div></div>
<span style="width:150px;text-align:center;font-size:24px;font-weight:700">{lab}</span>
<div style="flex:1"><div style="height:16px;width:{h / m * 100:.0f}%;background:{H[1]};border-radius:0 8px 8px 0"></div></div>
<span style="width:150px"><b class="anton" style="font-size:38px;color:{H[2]}">{fh}</b><span style="font-size:18px;color:rgba(255,255,255,.5)"> {hd}</span></span></div>"""
    cols = ""
    for s_ in ("away", "home"):
        st = short(r, s_)
        ps = ""
        for x in sorted(r.get("box", {}).get(s_, []), key=lambda x: -x["pts"])[:2]:
            ps += f"""<div style="margin-top:14px;display:flex;gap:16px;align-items:baseline">
<span class="anton" style="font-size:58px;line-height:.9;color:{st[2]};width:84px;text-align:right">{x['pts']}</span>
<div><div style="font-size:32px;font-weight:900;white-space:nowrap">{x['name']}<span style="font-size:20px;color:rgba(255,255,255,.5);font-weight:400">　#{x['number']}</span></div>
<div style="font-size:21px;color:rgba(255,255,255,.72);white-space:nowrap">{x['reb']}籃板 {x['ast']}助攻・投籃 {x['fg']}・三分 {x['three']}</div></div></div>"""
        cols += f'<div style="flex:1"><div style="font-size:30px;font-weight:900;color:{st[2]};border-bottom:3px solid {st[1]};padding-bottom:6px">{st[0]}</div>{ps}</div>'
    return f"""<div class="slide">
<div class="bg" style="background:linear-gradient(135deg,{A[1]}55 0,transparent 40%,transparent 60%,{H[1]}55 100%),#0a0a0d"></div>
<div class="streaks"></div><div class="grain"></div>
{header(r, 'Stats')}
<div style="position:absolute;left:56px;right:56px;top:120px">
<div style="display:flex;align-items:baseline;justify-content:space-between"><div style="font-size:64px;font-weight:900">數據對比</div>
<div style="font-size:28px;font-weight:700"><span style="color:{A[2]}">{A[0]}</span>　vs　<span style="color:{H[2]}">{H[0]}</span></div></div>
{rows}
<div style="font-size:34px;font-weight:900;margin-top:22px">得分王</div>
<div style="display:flex;gap:36px">{cols}</div></div>
{footer(r)}</div>"""


POSITIONS = [  # (position, label, metric label, metric fn, sort key)
    ("setter", "舉球", "舉球到位率", lambda x: _rate(x, "setting_excellent", "setting_total"), lambda x: x.get("setting_total") or 0),
    ("outside", "主攻", "攻擊成功率", lambda x: _rate(x, "attack_points", "attack_total"), lambda x: x.get("points") or 0),
    ("opposite", "舉對", "攻擊成功率", lambda x: _rate(x, "attack_points", "attack_total"), lambda x: x.get("points") or 0),
    ("middle", "攔中", "攔網得分", lambda x: f"{x.get('block_points') or 0}", lambda x: (x.get("block_points") or 0) * 3 + (x.get("points") or 0)),
    ("libero", "自由", "接發到位率", lambda x: _rate(x, "reception_excellent", "reception_total"), lambda x: (x.get("reception_total") or 0) + (x.get("dig_total") or 0)),
]


def _rate(x, made, total):
    t = x.get(total) or 0
    return f"{(x.get(made) or 0) / t * 100:.0f}%" if t else "—"


def volley_positions(r):
    """Position-by-position comparison (TPVL publishes positions and setting / reception / dig data)."""
    A, H = short(r, "away"), short(r, "home")
    rows = ""
    for pos, lab, metric, fn, key in POSITIONS:
        cells = []
        for s in ("away", "home"):
            cand = [dict(p["raw"], name=p["name"], points=p["points"]) for p in r["box"].get(s, [])
                    if p.get("raw", {}).get("position") == pos and (p["raw"].get("sets_played") or 0) > 0]
            best = max(cand, key=key) if cand else None
            cells.append(best)
        if not any(cells):
            continue
        def cell(x, st, align):
            if not x:
                return f'<div style="flex:1;text-align:{align};color:rgba(255,255,255,.35);font-size:28px">—</div>'
            return f"""<div style="flex:1;text-align:{align}"><div style="font-size:36px;font-weight:900;white-space:nowrap">{x['name']}</div>
<div style="font-size:24px;color:rgba(255,255,255,.7)">{x['points']} 分・{metric} <b style="color:{st[2]};font-size:30px">{fn(x)}</b></div></div>"""
        rows += f"""<div style="display:flex;align-items:center;gap:20px;padding:22px 0;border-top:2px solid rgba(255,255,255,.12)">
{cell(cells[0], A, 'right')}
<div style="width:120px;text-align:center;font-size:30px;font-weight:900;background:rgba(255,255,255,.1);border-radius:30px;padding:8px 0">{lab}</div>
{cell(cells[1], H, 'left')}</div>"""
    return f"""<div class="slide">
<div class="bg" style="background:linear-gradient(90deg,{A[1]}44 0,transparent 45%,transparent 55%,{H[1]}44 100%),#0a0a0d"></div>
<div class="streaks"></div><div class="grain"></div>
{header(r, 'Positions')}
<div style="position:absolute;left:64px;right:64px;top:150px">
<div style="font-size:68px;font-weight:900">位置對決</div>
<div style="display:flex;justify-content:space-between;font-size:34px;font-weight:900;margin:18px 0 6px">
<span style="color:{A[2]}">{A[0]}</span><span style="color:{H[2]}">{H[0]}</span></div>{rows}
<div style="font-size:22px;color:rgba(255,255,255,.5);margin-top:18px">每個位置取上場局數中表現最多的球員；數據來源：聯盟官網</div></div>
{footer(r)}</div>"""


# ======================================================================== big-type inner slides
# Every text on these pages is >= 36px (only the "@pro_sport.taiwan" mark is smaller), so they read
# on a phone even over the dark backgrounds. Content stays between y=140 and y=1250.
MIN_TEXT = 36
DIM = "rgba(255,255,255,.78)"


def _slide(bg, tag, inner, top=140):
    return f"""<div class="slide">
<div class="bg" style="background:{bg}"></div>
<div class="streaks"></div><div class="grain"></div>
<div class="top"><span class="pill">{tag}</span></div>
<div style="position:absolute;left:56px;right:56px;top:{top}px;text-wrap:pretty">{inner}</div>
{footer(None)}</div>"""


def team_chip(t):
    """Team name as its badge (short_dark tuple: name, colour, colour, key, field)."""
    return team_badge(t[3], t[0], t[4]) if len(t) > 4 else team_badge(None, t[0], t[1])


def _title(text, A, H):
    return f"""<div style="display:flex;align-items:baseline;justify-content:space-between;margin-bottom:18px">
 <div style="font-size:76px;font-weight:900">{text}</div>
 <div style="font-size:40px;font-weight:900;white-space:nowrap">{team_chip(A)}
  <span style="color:rgba(255,255,255,.45);font-size:36px"> vs </span>{team_chip(H)}</div></div>"""


def quarters_slide(r):
    """All quarters (and overtimes) on one page: score, what happened, top scorer."""
    A, H = short_dark(r, "away"), short_dark(r, "home")
    n = len(r["periods"])
    roomy = n <= 4
    rowh = (1250 - 270) // n if roomy else (1190 - 270) // n      # overtime: shorter rows, smaller score
    rows = ""
    for i, p in enumerate(r["periods"]):
        head, sub, accent = narrative.period_headline(r, i)
        ac = short_dark(r, accent)
        win = "away" if p["away_pts"] > p["home_pts"] else ("home" if p["home_pts"] > p["away_pts"] else None)
        sc = lambda s_: f"color:{short_dark(r, s_)[2]}" if win == s_ else "color:rgba(255,255,255,.5)"  # noqa: E731
        tops = [(s_, t) for s_ in ("away", "home") for t in p["top_scorers"][s_][:1]]
        star = max(tops, key=lambda x: x[1]["pts"]) if tops else None
        star_html = (f'<div style="font-size:38px;margin-top:6px;color:{DIM};white-space:nowrap">得分王 '
                     f'<b style="color:#fff">{star[1]["name"]} {star[1]["pts"]} 分</b></div>') if star else ""
        sub_html = (f'<div style="font-size:{MIN_TEXT}px;color:rgba(255,255,255,.82);margin-top:4px;line-height:1.3;display:-webkit-box;'
                    f'-webkit-line-clamp:{2 if roomy else 1};-webkit-box-orient:vertical;overflow:hidden">{sub}</div>') if sub else ""
        rows += f"""<div style="display:flex;gap:28px;align-items:center;height:{rowh}px;border-top:3px solid rgba(255,255,255,.16)">
<div style="width:250px;flex:0 0 250px">
 <div style="font-size:40px;font-weight:900;color:{DIM}">{narrative.zh_period(p['label'])}<span style="font-family:Chakra;font-size:36px;margin-left:12px;opacity:.8">{p['away_total']}–{p['home_total']}</span></div>
 <div class="anton" style="font-size:{100 if roomy else 72}px;line-height:1"><span style="{sc('away')}">{p['away_pts']}</span><span style="color:rgba(255,255,255,.3)">:</span><span style="{sc('home')}">{p['home_pts']}</span></div></div>
<div style="flex:1;min-width:0;border-left:10px solid {ac[1]};padding-left:24px">
 <div style="font-size:{max(44, fit(head, 56, 640))}px;font-weight:900;white-space:nowrap;overflow:hidden">{head}</div>
 {sub_html if roomy else ''}{star_html}</div></div>"""
    lead = "away" if r["away_score"] > r["home_score"] else "home"
    bg = f"radial-gradient(circle at 92% 0%,{short_dark(r, lead)[1]} 0,transparent 55%),#0a0a0d"
    return _slide(bg, "Quarters", _title("各節戰況", A, H) + rows)


LOWER_IS_BETTER = {"失誤"}


def _bars(items, A, H, rowh):
    """items: [(label, away_value, home_value, away_text, home_text)] -> mirrored bar rows.
    The better side of each row is drawn in its team colour, the other side dimmed."""
    out = ""
    for lab, a, h, fa, fh in items:
        m = max(a, h, 1)
        lead_a, lead_h = (a < h, h < a) if lab in LOWER_IS_BETTER else (a > h, h > a)
        out += f"""<div style="display:flex;align-items:center;gap:14px;height:{rowh}px">
<span class="anton" style="width:150px;text-align:right;font-size:60px;color:{'#fff' if lead_a else 'rgba(255,255,255,.5)'}">{fa}</span>
<div style="flex:1;display:flex;justify-content:flex-end"><div style="height:24px;width:{a / m * 100:.0f}%;background:{A[1]};opacity:{1 if lead_a else .55};border-radius:12px 0 0 12px"></div></div>
<span style="width:210px;text-align:center;font-size:40px;font-weight:900;white-space:nowrap">{lab}</span>
<div style="flex:1"><div style="height:24px;width:{h / m * 100:.0f}%;background:{H[1]};opacity:{1 if lead_h else .55};border-radius:0 12px 12px 0"></div></div>
<span class="anton" style="width:150px;font-size:60px;color:{'#fff' if lead_h else 'rgba(255,255,255,.5)'}">{fh}</span></div>"""
    return out


def basket_compare(r):
    """Team comparison only (players moved to their own page), big numbers."""
    A, H = short_dark(r, "away"), short_dark(r, "home")
    T = r.get("team_stats") or {}
    ta, th = T.get("away") or {}, T.get("home") or {}
    items = []
    for k, lab in (("field_goals", "投籃%"), ("three_pointers", "三分%"), ("free_throws", "罰球%")):
        (ma, aa), (mh, ah) = _ma(ta.get(k)), _ma(th.get(k))
        pa, ph = (ma / aa * 100 if aa else 0), (mh / ah * 100 if ah else 0)
        if aa or ah:
            items.append((lab, pa, ph, f"{pa:.0f}%", f"{ph:.0f}%"))
    for k, lab in (("rebounds", "籃板"), ("assists", "助攻"), ("steals", "抄截"), ("blocks", "阻攻"), ("turnovers", "失誤"),
                   ("points_in_paint", "禁區得分"), ("fast_break_points", "快攻得分"), ("second_chance_points", "二波得分")):
        if k in ta and k in th:
            items.append((lab, ta[k], th[k], f"{ta[k]}", f"{th[k]}"))
    rowh = min(100, (1230 - 270) // max(len(items), 1))
    bg = f"linear-gradient(135deg,{A[1]}66 0,transparent 42%,transparent 58%,{H[1]}66 100%),#0a0a0d"
    return _slide(bg, "Stats", _title("數據對比", A, H) + _bars(items, A, H, rowh))


def players_slide(r, volley=False):
    """Each team's top three scorers, stacked full width so every line can be large."""
    A, H = short_dark(r, "away"), short_dark(r, "home")
    key = "points" if volley else "pts"
    blocks = ""
    for s_ in ("away", "home"):
        st = short_dark(r, s_)
        rows = ""
        for x in sorted(r.get("box", {}).get(s_, []), key=lambda x: -(x.get(key) or 0))[:3]:
            if volley:
                eff = f"・攻擊率 {x['attack'] / x['attack_attempts'] * 100:.0f}%" if x.get("attack_attempts") else ""
                line = f"攻擊 {x['attack']}・攔網 {x['block']}・發球 {x['ace']}{eff}"
            else:
                bits = [f"{x[k]} {lab}" for k, lab in (("reb", "籃板"), ("ast", "助攻")) if x.get(k)]
                line = "・".join(bits + [f"投籃 {x['fg']}", f"三分 {x['three']}"])
            rows += f"""<div style="display:flex;align-items:center;gap:26px;height:128px;border-top:2px solid rgba(255,255,255,.12)">
<span class="anton" style="width:140px;text-align:right;font-size:96px;line-height:1;color:{st[2]}">{x.get(key) or 0}</span>
<div style="min-width:0"><div style="font-size:52px;font-weight:900;white-space:nowrap;line-height:1.15">{x['name']}<span style="font-size:36px;color:rgba(255,255,255,.55);font-weight:400"> #{x['number']}</span></div>
<div style="font-size:{max(MIN_TEXT, fit(line, 38, 780))}px;color:{DIM};white-space:nowrap;margin-top:2px">{line}</div></div></div>"""
        blocks += f"""<div style="margin-bottom:18px"><div style="display:flex;align-items:center;gap:18px;font-size:46px;font-weight:900">
{team_chip(st)}<span style="font-size:38px;color:{DIM};font-weight:700">得分前三</span></div>{rows}</div>"""
    bg = f"linear-gradient(180deg,{A[1]}55 0,#0a0a0d 45%,#0a0a0d 55%,{H[1]}55 100%)"
    return _slide(bg, "Players", f'<div style="font-size:76px;font-weight:900;margin-bottom:6px">得分王</div>{blocks}')


def volley_compare(r):
    """Where each side's points came from, big."""
    A, H = short_dark(r, "away"), short_dark(r, "home")
    tot = {s: sum(p[f"{s}_pts"] for p in r["periods"]) for s in ("away", "home")}
    agg = {s: {k: sum(x.get(k, 0) for x in r["box"].get(s, [])) for k in ("attack", "block", "ace", "points")} for s in ("away", "home")}
    for s in ("away", "home"):
        agg[s]["gift"] = max(0, tot[s] - agg[s]["points"])
    items = [("總得分", tot["away"], tot["home"], f"{tot['away']}", f"{tot['home']}")]
    for k, lab in (("attack", "攻擊得分"), ("block", "攔網得分"), ("ace", "發球得分"), ("gift", "對手失誤")):
        items.append((lab, agg["away"][k], agg["home"][k], f"{agg['away'][k]}", f"{agg['home'][k]}"))
    sets = "".join(f"""<div style="flex:1;text-align:center;background:rgba(255,255,255,.07);padding:12px 0;border-top:8px solid {short_dark(r, 'away' if p['away_pts'] > p['home_pts'] else 'home')[1]}">
<div style="font-size:36px;color:{DIM}">{'決勝局' if p['label'] == 'S5' else '第' + '一二三四五'[i] + '局'}</div>
<div class="anton" style="font-size:60px">{p['away_pts']}-{p['home_pts']}</div></div>""" for i, p in enumerate(r["periods"]))
    bg = f"linear-gradient(135deg,{A[1]}66 0,transparent 42%,transparent 58%,{H[1]}66 100%),#0a0a0d"
    return _slide(bg, "Stats", _title("得分來源", A, H) + _bars(items, A, H, 120)
                  + f'<div style="display:flex;gap:12px;margin-top:40px">{sets}</div>')


def positions_slide(r):
    """Position-by-position comparison, three big lines per player."""
    A, H = short_dark(r, "away"), short_dark(r, "home")
    rows = ""
    for pos, lab, metric, fn, key in POSITIONS:
        cells = []
        for s in ("away", "home"):
            cand = [dict(p["raw"], name=p["name"], points=p["points"]) for p in r["box"].get(s, [])
                    if p.get("raw", {}).get("position") == pos and (p["raw"].get("sets_played") or 0) > 0]
            cells.append(max(cand, key=key) if cand else None)
        if not any(cells):
            continue

        def cell(x, st, align):
            if not x:
                return f'<div style="flex:1;text-align:{align};color:rgba(255,255,255,.35);font-size:40px">—</div>'
            return f"""<div style="flex:1;min-width:0;text-align:{align}">
<div style="font-size:{max(40, fit(x['name'], 46, 380))}px;font-weight:900;white-space:nowrap;line-height:1.15">{x['name']}</div>
<div style="font-size:36px;color:{DIM};white-space:nowrap;line-height:1.2">{x['points']} 分・{metric}</div>
<div class="anton" style="font-size:50px;line-height:1;color:{st[2]}">{fn(x)}</div></div>"""
        rows += f"""<div style="display:flex;align-items:center;gap:18px;padding:10px 0;border-top:3px solid rgba(255,255,255,.14)">
{cell(cells[0], A, 'right')}
<div style="width:120px;flex:0 0 120px;text-align:center;font-size:40px;font-weight:900;background:rgba(255,255,255,.14);border-radius:36px;padding:10px 0">{lab}</div>
{cell(cells[1], H, 'left')}</div>"""
    bg = f"linear-gradient(90deg,{A[1]}55 0,transparent 45%,transparent 55%,{H[1]}55 100%),#0a0a0d"
    return _slide(bg, "Positions", _title("位置對決", A, H) + rows)


def standings_slide(r):
    """League table after this game; the two teams in the post are highlighted.
    Every text is >= MIN_TEXT (36px); column widths are fixed so numbers never collide."""
    st = r.get("standings")
    if not st or not st.get("rows"):
        return None
    volley = r.get("sport") == "volleyball"
    keys = {r["home"]["key"], r["away"]["key"]}
    n = len(st["rows"])
    rowh = max(96, min(140, (1150 - 330) // max(n, 1)))   # 4 teams: 140px rows, 7 teams: 117px
    cols = ([("勝", 84), ("敗", 84), ("積分", 110), ("近況", 160)] if volley else
            [("勝", 84), ("敗", 84), ("勝率", 132), ("勝差", 104), ("近況", 160)])
    hdr = "".join(f'<div style="width:{w}px;text-align:center">{c}</div>' for c, w in cols)
    body = ""
    for t in st["rows"]:
        sty = TEAM_STYLE.get(t["key"])
        main = sty[1] if sty else (t.get("color") or "#888")
        h_ = main.lstrip("#")
        if sum(int(h_[i:i + 2], 16) for i in (0, 2, 4)) < 200:    # too dark to see on the dark table
            main = sty[2] if sty else _lighten(main)
        name = sty[0] if sty else t["name"]
        hi = t["key"] in keys
        vals = [t["w"], t["l"], t["pts"]] if volley else [t["w"], t["l"], f"{t['pct']:.3f}".lstrip("0") if t["pct"] < 1 else "1.000",
                                                           "—" if not t.get("gb") else (f"{t['gb']:.1f}".rstrip("0").rstrip("."))]
        cells = "".join(f'<div class="anton" style="width:{w}px;text-align:center;font-size:{56 if hi else 50}px;line-height:1">{v}</div>'
                        for v, (_, w) in zip(vals, cols))
        cells += f'<div style="width:{cols[-1][1]}px;text-align:center;font-size:38px;color:rgba(255,255,255,.85);white-space:nowrap">{t["streak"]}</div>'
        body += f"""<div style="display:flex;align-items:center;height:{rowh}px;border-top:2px solid rgba(255,255,255,.12);
{'background:linear-gradient(90deg,' + main + '77,transparent 85%);' if hi else ''}">
<div class="anton" style="width:64px;flex:none;text-align:center;font-size:50px;color:rgba(255,255,255,{1 if hi else .6})">{t['rank']}</div>
<div style="width:16px;flex:none;height:{rowh - 40}px;background:{main};margin:0 18px 0 6px"></div>
<div style="flex:1;min-width:0;font-size:{fit(name, 56 if hi else 50, 290)}px;font-weight:900;white-space:nowrap;overflow:hidden">{name}</div>{cells}</div>"""
    base, acc = LEAGUE_THEME.get(r.get("league", "tpbl"), ("#0a0a0d", "#ffffff"))
    title = st.get("title", "戰績排行")
    return f"""<div class="slide">
<div class="bg" style="background:radial-gradient(circle at 85% 0%,{base} 0,transparent 70%),linear-gradient(180deg,{base} 0,#07090d 85%)"></div>
<div class="streaks"></div><div class="grain"></div>
{header(r, 'Standings')}
<div style="position:absolute;left:56px;right:56px;top:140px">
<div style="display:flex;align-items:baseline;justify-content:space-between;gap:20px">
<div style="font-size:{fit(title, 72, 700)}px;font-weight:900;color:{acc};white-space:nowrap">{title}</div>
<div style="font-size:38px;color:rgba(255,255,255,.7);white-space:nowrap">截至 {st['asof']}</div></div>
<div style="display:flex;align-items:center;height:64px;margin-top:16px;font-size:36px;font-weight:700;color:rgba(255,255,255,.65)">
<div style="width:104px;flex:none"></div><div style="flex:1"></div>{hdr}</div>{body}
<div style="font-size:36px;line-height:1.35;color:rgba(255,255,255,.6);margin-top:18px">{short_note(st.get('note', ''))}</div></div>
{footer(r)}</div>"""


def short_note(note):
    """Table footnote short enough for two lines at 36px."""
    note = note.replace("（勝率相同以勝場數排列）", "")
    note = note.replace("3-0／3-1 勝得 3 分、3-2 勝得 2 分、2-3 敗得 1 分", "3-0、3-1 勝 3 分・3-2 勝 2 分・2-3 敗 1 分")
    return note


def volley_leaders(r):
    """Last volleyball slide: each team's top scorers with how they scored (attack / block / ace)."""
    W = "away" if r["away_score"] > r["home_score"] else "home"
    col = short(r, W)[1]
    blocks = ""
    for side in (W, "home" if W == "away" else "away"):
        st = short(r, side)
        rows = ""
        for p in sorted(r["box"][side], key=lambda x: -x["points"])[:3]:
            rows += f"""<div style="display:flex;align-items:baseline;gap:28px;margin-top:10px">
<span class="anton" style="font-size:80px;line-height:.9;color:{st[2]};width:130px;text-align:right">{p['points']}</span>
<div><div style="font-size:42px;font-weight:900">{p['name']}<span style="font-size:26px;color:rgba(255,255,255,.55);font-weight:400">　背號 {p['number']}</span></div>
<div style="font-size:26px;color:rgba(255,255,255,.75)">攻擊 {p['attack']}　攔網 {p['block']}　發球 {p['ace']}</div></div></div>"""
        blocks += f"""<div style="margin-top:28px"><div style="font-size:40px;font-weight:900;color:{st[2]};border-bottom:2px solid rgba(255,255,255,.2);padding-bottom:10px">{r[side]['name']}</div>{rows}</div>"""
    return f"""<div class="slide">
<div class="bg" style="background:radial-gradient(circle at 80% 10%,{col} 0,transparent 60%),#0a0a0d"></div>
<div class="streaks"></div><div class="grain"></div>
{header(r, 'Leaders')}
<div style="position:absolute;left:64px;right:64px;top:150px">
<div style="font-size:68px;font-weight:900">全場得分王</div>{blocks}</div>
{footer(r)}</div>"""


def split_glow(r, i):
    c1, c2 = leader_colors(r, i)
    if c1 == c2:
        return f"radial-gradient(circle at 80% 15%,{c1} 0,transparent 62%),#0a0a0d"
    # tied: one glow per team, left and right
    return (f"radial-gradient(circle at 10% 12%,{c1} 0,transparent 52%),"
            f"radial-gradient(circle at 90% 12%,{c2} 0,transparent 52%),#0a0a0d")


def leader_side(r, i):
    """Side leading on total score after period i, or None if tied."""
    p = r["periods"][i]
    d = p["away_total"] - p["home_total"]
    return "away" if d > 0 else "home" if d < 0 else None


def leader_colors(r, i):
    """(colour, colour): same twice for a leader, both teams' colours when tied (away, home)."""
    s = leader_side(r, i)
    if s:
        return short(r, s)[1], short(r, s)[1]
    return short(r, "away")[1], short(r, "home")[1]


def period_total_label(r, i):
    p = r["periods"][i]
    if r.get("sport") == "volleyball":
        return "最終局數" if i == len(r["periods"]) - 1 else "目前局數"
    if i == len(r["periods"]) - 1:
        return "終場比分"
    return "半場總比分" if p["label"] == "Q2" else narrative.zh_period(p["label"]) + "結束總比分"


LAYOUTS = ["split", "paper", "poster", "board"]

# Every league has its own cover design, so a post's league is clear from the grid at a glance.
LEAGUE_LAYOUT = {"tpbl": "poster", "plg": "paper", "tpvl": "split", "tvl-men": "board", "tvl-women": "board"}


def league_layout(r):
    return LEAGUE_LAYOUT.get(r.get("league") or "tpbl", "split")     # TPBL results carry no league field


def pick_style(r, hist, has_star):
    """Rotate the cover styles: never the style this league's previous post used, nor one of the
    last few posts overall; among the rest, the one used least recently. A re-render keeps its style."""
    import designs
    keys = [k for k, _ in designs.STYLES if has_star or k not in designs.NEEDS_STAR]
    lg = r.get("league") or "tpbl"
    used = [h.get("style") for h in hist if h.get("style")]
    same_league = [h.get("style") for h in hist if h.get("style") and (h.get("league") or "tpbl") == lg]
    banned = set(used[-4:]) | set(same_league[-1:])
    pool = [k for k in keys if k not in banned] or keys
    last_seen = {k: max([i for i, u in enumerate(used) if u == k], default=-1) for k in pool}
    return min(pool, key=lambda k: (last_seen[k], keys.index(k)))


def progress_dots(n, total, r):
    """Where this page sits in the carousel: one dot per page, the current one a wider pill in the league accent."""
    acc = LEAGUE_THEME.get(r.get("league", "tpbl"), ("#222", "#fff"))[1]
    dots = "".join(f'<span style="display:inline-block;height:14px;border-radius:7px;margin-right:10px;'
                   f'width:{44 if i == n else 14}px;background:{acc if i == n else "rgba(255,255,255,.35)"}"></span>'
                   for i in range(1, total + 1))
    return f'<div data-dots="{n}/{total}" style="position:absolute;left:64px;bottom:60px;line-height:0;z-index:21">{dots}</div>'


def build_slides(r, g, style, art=None):
    """HTML of every slide of a result post: rotating cover style, inner pages, league table."""
    import designs
    volley = r.get("sport") == "volleyball"
    layout = league_layout(r)
    if volley and layout not in ("split", "board"):
        layout = "split"
    if volley:
        first = board_cover(r) if layout == "board" else cover(r, art)
        slides = [first] + ([] if r.get("no_box") else [volley_compare(r), players_slide(r, volley=True)])
        if any(p.get("raw", {}).get("position") for s_ in ("home", "away") for p in r["box"].get(s_, [])):
            slides.append(positions_slide(r))
    elif layout == "split":
        slides = [cover(r, art)]
    else:
        import themes
        c, q = themes.THEMES[layout]
        slides = [c(r)]
    if not volley:   # cover (design per league) + first half + second half (with OT) + team stats
        n = len(r["periods"])
        slides += [quarters_slide(r), basket_compare(r), players_slide(r)]
    last = standings_slide(r)            # every post ends with the league table
    if last:
        slides.append(last)
    slides[0] = dict(designs.STYLES)[style](g)          # rotating cover style; it carries its own league bar
    frames = [""] + [league_frame(r) + progress_dots(n, len(slides), r) for n in range(2, len(slides) + 1)]
    slides = [sl[:sl.rstrip().rfind("</div>")] + fr + "</div>" for sl, fr in zip(slides, frames)]
    return slides


def render(result_path, out_dir, art=None, layout="auto"):
    r = json.loads(pathlib.Path(result_path).read_text(encoding="utf-8"))
    # headline plan: avoid phrasings used in the last ~10 posts
    hist_path = HERE / "headline_history.json"
    hist = json.loads(hist_path.read_text(encoding="utf-8")) if hist_path.exists() else []
    previous = next((h.get("style") for h in hist if h["game_id"] == r["game_id"]), None)
    hist = [h for h in hist if h["game_id"] != r["game_id"]]  # re-rendering a game ignores its own entry
    recent = [ph for h in hist[-10:] for ph in h["phrases"]]
    volley = r.get("sport") == "volleyball"
    if volley:
        import volley_narrative
        plan = volley_narrative.plan(r, recent)
    else:
        plan = narrative.plan(r, recent)
    import designs
    g = designs.game_from(r, plan["cover"])
    style = layout if layout in dict(designs.STYLES) else (previous or pick_style(r, hist, bool(g["star"])))
    hist.append({"game_id": r["game_id"], "phrases": plan["phrases"], "style": style, "league": r.get("league") or "tpbl"})
    pathlib.Path(out_dir).mkdir(parents=True, exist_ok=True)
    (pathlib.Path(out_dir) / "plan.json").write_text(json.dumps(
        {"cover": list(plan["cover"]), "periods": [list(x[:2]) for x in plan["periods"]]}, ensure_ascii=False, indent=1), encoding="utf-8")
    hist_path.write_text(json.dumps(hist[-50:], ensure_ascii=False, indent=1), encoding="utf-8")
    os.makedirs(out_dir, exist_ok=True)
    # Pre-publish gate: every slide goes through tools/check_visuals (info, size, position, team colour)
    # as it is drawn. A cover that fails is swapped for the next style that passes; anything else that
    # fails writes CHECK_FAILED.txt, and publish.py holds the post.
    import sys as _sys
    _sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
    import check_visuals
    failed = pathlib.Path(out_dir) / "CHECK_FAILED.txt"
    failed.unlink(missing_ok=True)
    problems = [f"data: {p}" for p in check_visuals.data_problems(r) if "warning" not in p]
    paths = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1080, "height": 1350})
        order = [style] + [k for k, _ in designs.STYLES if k != style and not (k in designs.NEEDS_STAR and not g["star"])]
        for cand in order:                                # cover: first style in rotation order that passes
            slides = build_slides(r, g, cand, art)
            cover_probs = check_visuals.check_page(pg, slides[0], 1, r, g, cand)[1]
            if not cover_probs:
                break
            print(f"cover style {cand} failed the check, trying the next: {cover_probs[:2]}")
        else:
            problems += [f"cover: {p}" for p in cover_probs]
        if cand != style:
            style = cand
            hist[-1]["style"] = style
            hist_path.write_text(json.dumps(hist[-50:], ensure_ascii=False, indent=1), encoding="utf-8")
        for n, body in enumerate(slides, 1):
            if n > 1:
                problems += [f"slide {n}: {p}" for p in check_visuals.check_page(pg, body, n, r, g, style)[1]]
            doctype = "<!DOCTYPE html>" if n == 1 else ""          # cover styles are written for standards mode
            pg.set_content(f"{doctype}<html><head><meta charset=utf-8><style>{designs.CSS}</style></head><body>{body}</body></html>")
            pg.wait_for_timeout(150)
            path = os.path.join(out_dir, f"{naming.result_slug(r)}_{n:02d}.png")
            pg.screenshot(path=path)
            paths.append(path)
        b.close()
    if problems:
        failed.write_text("\n".join(problems) + "\n", encoding="utf-8")
        print("CHECK FAILED — this post will be held:\n  " + "\n  ".join(problems))
    return paths


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("result"); ap.add_argument("out_dir")
    ap.add_argument("--layout", default="auto", help="auto (rotate) or a cover style name from designs.STYLES")
    ap.add_argument("--art")
    a = ap.parse_args()
    print("\n".join(render(a.result, a.out_dir, a.art, a.layout)))
