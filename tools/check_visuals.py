"""
Sanity check for new visuals: draws every cover design and every inner page for sample games and checks

  1. accurate info  every page shows what it should, taken from the game data: both team names and
                    final scores on covers, each period's score, top scorers with their points,
                    team stats, standings rows; and the data agrees with itself (periods add up to the
                    final score, sets won match the set count, box-score points add up)
  2. font size      no text below the minimum: covers 30 px, inner pages 36 px (MIN_TEXT); the handle,
                    the league tab and the page tag are exempt
  3. positions      tools/layout_audit.py: grid-crop margins, off-canvas text, colliding text

  python tools/check_visuals.py [data.json ...]
      default: the newest result of each league in outputs/results (+ the test fixtures)
      writes outputs/checks/visual_check.html (every slide as a thumbnail, problems listed under it)
      exit 1 if any problem
"""
from __future__ import annotations

import base64
import glob
import html as H
import io
import json
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "render"))
sys.path.insert(0, str(ROOT / "tools"))

COVER_MIN, INNER_MIN = 30, 36
INTENDED = {("cover:riso", "overlap")}          # riso prints the score twice on purpose

TEXT_JS = r"""() => {
  const runs = []; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = w.nextNode())) {
    const t = n.textContent.trim(); if (!t) continue;
    const el = n.parentElement, cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const exempt = !!el.closest('[data-league-tab], .pill, .brand, .top') || /@pro_sport\.taiwan/.test(t);
    runs.push({t, size: parseFloat(cs.fontSize), exempt, svg: !!el.closest('svg')});
  }
  return runs;
}"""


def compact(s):
    return re.sub(r"\s+", "", s)


# ------------------------------------------------------------------ data consistency
def data_problems(r):
    out = []
    volley = r.get("sport") == "volleyball"
    per = r.get("periods") or []
    if volley:
        won = {s: sum(1 for p in per if p[f"{s}_pts"] > p[f"{o}_pts"]) for s, o in (("away", "home"), ("home", "away"))}
        for s in ("away", "home"):
            if per and won[s] != r[f"{s}_score"]:
                out.append(f"data: {s} won {won[s]} sets in the set scores but the score says {r[s + '_score']}")
    else:
        for s in ("away", "home"):
            tot = sum(p[f"{s}_pts"] for p in per)
            if per and tot != r[f"{s}_score"]:
                out.append(f"data: {s} periods add up to {tot}, final score {r[s + '_score']}")
            box = r.get("box", {}).get(s) or []
            if box and sum(x.get("pts") or 0 for x in box) != r[f"{s}_score"]:
                out.append(f"data (warning): {s} box-score points add up to {sum(x.get('pts') or 0 for x in box)}, final {r[s + '_score']}")
    st = r.get("standings") or {}
    keys = {row.get("key") for row in st.get("rows", [])}
    for s in ("away", "home"):
        if st.get("rows") and r[s].get("key") not in keys:
            out.append(f"data: {s} team {r[s].get('key')} missing from the standings")
    return out


# ------------------------------------------------------------------ what each page must show
def expected(r, kind, g):
    """[(label, text that must appear in the page's text, whitespace removed)]"""
    import render as R
    volley = r.get("sport") == "volleyball"
    A, Hm = R.short(r, "away")[0], R.short(r, "home")[0]
    need = []
    if kind == "cover":
        need += [("away name", A), ("home name", Hm), ("away score", str(r["away_score"])), ("home score", str(r["home_score"]))]
        # (not every design has a star box; when it has, check_page checks the points next to it)
    elif kind == "Quarters":
        for p in r["periods"]:
            need.append((f"{p['label']} score", f"{p['away_pts']}:{p['home_pts']}"))
    elif kind == "Stats" and not volley:
        T = r.get("team_stats") or {}
        for s in ("away", "home"):
            t = T.get(s) or {}
            m, a = (int(x) for x in str(t.get("field_goals", "0/0")).split("/"))
            if a:
                need.append((f"{s} FG%", f"{m / a * 100:.0f}%"))
            for k in ("rebounds", "assists"):
                if k in t:
                    need.append((f"{s} {k}", str(t[k])))
    elif kind == "Stats" and volley:
        for p in r["periods"]:
            need.append((f"{p['label']} set score", f"{p['away_pts']}-{p['home_pts']}"))
        for s in ("away", "home"):
            need.append((f"{s} total points", str(sum(p[f"{s}_pts"] for p in r["periods"]))))
    elif kind == "Players":
        key = "points" if volley else "pts"
        for s in ("away", "home"):
            for x in sorted(r.get("box", {}).get(s, []), key=lambda x: -(x.get(key) or 0))[:3]:
                need += [(f"{s} top scorer", x["name"]), (f"{x['name']} points", str(x.get(key) or 0))]
    elif kind == "Standings":
        for row in (r.get("standings") or {}).get("rows", []):
            need += [(f"standings {row['name']}", row["name"]), (f"{row['name']} wins", str(row["w"]))]
    return need


COLOUR_JS = r"""() => {
  // every colour a team visibly carries: text, fills, borders, glows, svg — scoped to that team's data-team elements
  const out = {away: [], home: []};
  const rgb = str => (str.match(/rgba?\([^)]*\)/g) || []).map(c => c.match(/[\d.]+/g).map(Number))
                       .filter(v => v.length < 4 || v[3] > .3).map(v => v.slice(0, 3));
  for (const el of document.querySelectorAll('body *')) {
    const host = el.closest('[data-team]'); if (!host || el.closest('[data-league-tab]')) continue;
    const side = host.dataset.team; if (!out[side]) continue;
    const cs = getComputedStyle(el), r = el.getBoundingClientRect();
    if (cs.display === 'none' || cs.visibility === 'hidden' || r.width * r.height < 40) continue;
    const own = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
    if (own) out[side].push(...rgb(cs.color), ...rgb(cs.textShadow), ...rgb(cs.webkitTextStroke || ''), ...rgb(cs.webkitTextStrokeColor || ''));
    if (r.width * r.height > 900) out[side].push(...rgb(cs.backgroundColor), ...rgb(cs.backgroundImage), ...rgb(cs.boxShadow));
    if (parseFloat(cs.borderTopWidth) >= 3 || parseFloat(cs.borderLeftWidth) >= 3) out[side].push(...rgb(cs.borderTopColor), ...rgb(cs.borderLeftColor));
    if (el instanceof SVGElement) out[side].push(...rgb(cs.fill), ...rgb(cs.stroke));
  }
  return out;
}"""


def _hsv(c):
    import colorsys
    return colorsys.rgb_to_hsv(*[x / 255 for x in c])


def _chromatic(c, sat=.18):
    h, s, v = _hsv(c)
    return s >= sat and v >= .25


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def team_colour_problems(seen, g):
    """Each team must visibly carry a real (not black/white/grey) colour from its own palette."""
    import render as R
    probs = []
    for side in ("away", "home"):
        t = g[side]
        pal = [_hex(c) for c in R.TEAM_PALETTE.get(t.get("key"), []) + [t["main"], t["acc"]] if c and c.startswith("#")]
        want = [c for c in pal if _chromatic(c, .25)]
        if not want:
            continue                                   # an all-neutral palette has nothing to show
        hues = [_hsv(c)[0] for c in want]
        got = [c for c in seen.get(side, []) if _chromatic(tuple(c))]
        ok = any(min(abs(_hsv(c)[0] - h), 1 - abs(_hsv(c)[0] - h)) <= 20 / 360 for c in got for h in hues)
        if not ok:
            probs.append(f"colour: {t['short']} shows none of its team colours (only black/white/grey or other hues)")
    return probs


def page_kind(html_, n):
    if n == 1:
        return "cover"
    m = re.search(r'<span class="pill">([^<]+)</span>', html_)
    return m.group(1) if m else f"page {n}"


def check_page(page, html_, n, r, g, style):
    import layout_audit
    doctype = "<!DOCTYPE html>" if n == 1 else ""
    import designs
    page.set_content(f"{doctype}<html><head><meta charset=utf-8><style>{designs.CSS}</style></head><body>{html_}</body></html>")
    page.wait_for_timeout(90)
    kind = page_kind(html_, n)
    name = f"cover:{style}" if n == 1 else kind
    probs = []
    runs = page.evaluate(TEXT_JS)
    text = compact(" ".join(x["t"] for x in runs))
    for label, want in expected(r, kind, g):
        if compact(want) not in text:
            probs.append(f"info: {label} '{want}' not on the page")
    if n == 1 and g.get("star") and compact(g["star"]["name"]) in text and str(g["star"]["pts"]) not in text:
        probs.append(f"info: star player {g['star']['name']} shown without their {g['star']['pts']} points")
    floor = COVER_MIN if n == 1 else INNER_MIN
    small = sorted({(x["size"], x["t"][:16]) for x in runs if not x["exempt"] and x["size"] < floor - 0.5})
    for size, t in small[:6]:
        probs.append(f"size: '{t}' is {size:.0f}px (min {floor})")
    if n == 1:
        probs += team_colour_problems(page.evaluate(COLOUR_JS), g)
    for p in layout_audit.problems(page.evaluate(layout_audit.JS), 1080, 1350):
        if (name, p.split(":")[0]) not in INTENDED:
            probs.append(f"position: {p}")
    shot = page.screenshot(type="jpeg", quality=70)
    return name, probs, shot


def thumb(jpg):
    from PIL import Image
    im = Image.open(io.BytesIO(jpg))
    im.thumbnail((360, 450))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=72)
    return base64.b64encode(b.getvalue()).decode()


def default_inputs():
    out = []
    for lg in ("tpbl", "plg", "tpvl", "tvl-men", "tvl-women"):
        found = sorted(glob.glob(str(ROOT / "outputs" / "results" / f"{lg}-*" / "data.json")))
        if found:
            out.append(found[-1])
    return out or [str(ROOT / "tests" / "fixtures" / f) for f in ("tpbl_game.json", "tpvl_game.json")]


def run(paths, out_html=ROOT / "outputs" / "checks" / "visual_check.html", all_covers=True):
    import designs
    import narrative
    import render as R
    from playwright.sync_api import sync_playwright
    report, total = [], 0
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        page = b.new_page(viewport={"width": 1080, "height": 1350})
        for path in paths:
            r = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
            if r.get("sport") == "volleyball":
                import volley_narrative
                plan = volley_narrative.plan(r, [])
            else:
                plan = narrative.plan(r, [])
            g = designs.game_from(r, plan["cover"])
            game = {"title": f"{r.get('league', 'tpbl')} {r['date']} {R.short(r, 'away')[0]} {r['away_score']}–{r['home_score']} {R.short(r, 'home')[0]}",
                    "data": data_problems(r), "slides": []}
            total += sum(1 for p in game["data"] if "warning" not in p)
            styles = [k for k, _ in designs.STYLES if not (k in designs.NEEDS_STAR and not g["star"])]
            for i, style in enumerate(styles if all_covers else styles[:1]):
                slides = R.build_slides(r, g, style)
                todo = list(enumerate(slides, 1)) if i == 0 else [(1, slides[0])]
                for n, html_ in todo:
                    name, probs, shot = check_page(page, html_, n, r, g, style)
                    total += len(probs)
                    game["slides"].append((name, probs, thumb(shot)))
            report.append(game)
        b.close()
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(page_html(report, total), encoding="utf-8")
    return report, total


def page_html(report, total):
    parts = [f"""<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="utf-8"><title>Visual check</title>
<style>body{{font-family:system-ui,'Noto Sans CJK TC',sans-serif;background:#f4f4f2;color:#111;margin:24px}}
h1{{font-size:22px}} h2{{font-size:18px;margin-top:32px}} .grid{{display:flex;flex-wrap:wrap;gap:14px}}
.card{{width:360px;background:#fff;border-radius:10px;overflow:hidden;box-shadow:0 1px 4px rgba(0,0,0,.12)}}
.card img{{width:360px;display:block}} .card.bad{{outline:4px solid #d62828}} .card .n{{padding:8px 10px;font-weight:700}}
.card ul{{margin:0;padding:0 10px 10px 26px;font-size:13px;color:#a11}} .ok{{color:#1a7f37}} .data{{color:#a11}}</style></head><body>
<h1>Visual check: {'<span class="ok">no problems</span>' if not total else f'<span class="data">{total} problem(s)</span>'}</h1>
<p>Every cover design and inner page for one recent game per league. Red outline = something to look at.
Checks: the page shows the right names/scores/stats from the data; text at least 30 px (covers) / 36 px (inner pages);
text inside the profile-grid crop, on the canvas and not colliding.</p>"""]
    for game in report:
        parts.append(f"<h2>{H.escape(game['title'])}</h2>")
        if game["data"]:
            parts.append("<ul class='data'>" + "".join(f"<li>{H.escape(p)}</li>" for p in game["data"]) + "</ul>")
        parts.append("<div class='grid'>")
        for name, probs, img in game["slides"]:
            items = "".join(f"<li>{H.escape(p)}</li>" for p in probs)
            parts.append(f"<div class='card{' bad' if probs else ''}'><img src='data:image/jpeg;base64,{img}'>"
                         f"<div class='n'>{H.escape(name)} {'✓' if not probs else ''}</div>{'<ul>' + items + '</ul>' if items else ''}</div>")
        parts.append("</div>")
    parts.append("</body></html>")
    return "".join(parts)


if __name__ == "__main__":
    paths = sys.argv[1:] or default_inputs()
    report, total = run(paths)
    for game in report:
        bad = [(n, p) for n, ps, _ in game["slides"] for p in ps]
        print(f"== {game['title']}: {len(game['slides'])} slides, {len(bad) + len(game['data'])} problem(s)")
        for p in game["data"]:
            print("  ", p)
        for n, p in bad:
            print(f"   {n}: {p}")
    print(f"report: outputs/checks/visual_check.html  ({total} problem(s))")
    sys.exit(1 if total else 0)
