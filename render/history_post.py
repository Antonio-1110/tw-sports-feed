"""
Render one history post slide (1080x1350 PNG) from an idea found by history_finder.py, plus its caption.

  python render/history_post.py idea.json out_dir      # idea.json: one idea, from history_finder.py --json

Type, shapes and colour only (no logos, no photos), like the other covers. This only writes files:
nothing here publishes.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "render"), str(ROOT / "sources")]
import designs as D  # noqa: E402
import render as R  # noqa: E402
from history_finder import LEAGUES, STATS  # noqa: E402

# Team names as stored for past games -> the team key that holds its colours. Franchises that are gone
# or have been renamed get a neutral colour instead of a guess.
KEYS = {"勇士": "braves", "臺北富邦勇士": "braves", "領航猿": "pilots", "桃園領航猿": "pilots", "獵鷹": "ghosthawks",
        "洋基工程": "ark", "方舟": "ark", "攻城獅": "lioneers", "新竹街口攻城獅": "lioneers",
        "夢想家": "dreamers", "福爾摩沙台新夢想家": "dreamers", "國王": "kings", "新北國王": "kings",
        "特攻": "dea", "海神": "aquas", "戰神": "mars", "雲豹": "leopards"}


def _team(name):
    key = KEYS.get(name, name)
    return {"key": key, "name": name, "color": "#5a6070"}


def _colour(name):
    """The team's one colour on a dark page (same rule as the result posts' inner pages)."""
    _, field, ink = R.short({"t": _team(name)}, "t")
    return R.hue(field, ink)


def _date(d):
    y, m, dd = d.split("-")
    return f"{y}.{int(m)}.{int(dd)}"


def slide(i):
    f, league = i["facts"], i["league"]
    base, accent = R.LEAGUE_THEME.get(league, ("#222222", "#ffffff"))
    hero = f.get("team") or f["winner"]
    col = _colour(hero)
    big = str(f.get("value") or f"{f['winner_score']}-{f['loser_score']}")
    unit = STATS.get(f.get("stat"), "") if f.get("value") else ""
    who = f.get("player") or i["title"]
    line = "".join(
        f'<div style="flex:1;border-left:4px solid {col};padding-left:22px"><div style="font-family:Anton;font-size:84px;line-height:1">{v}</div>'
        f'<div style="font-size:34px;color:#b9bcc6;margin-top:8px">{STATS[k]}</div></div>'
        for k, v in (f.get("line") or {}).items() if k != f.get("stat"))
    badge = lambda n: R.team_badge(KEYS.get(n), n, R.short({"t": _team(n)}, "t")[1], 44)  # noqa: E731
    return f"""<div class="slide" style="background:#0a0a0d">
<div style="position:absolute;inset:0;background:radial-gradient(ellipse at 85% 30%,{col}55 0,transparent 60%)"></div>
<div style="position:absolute;left:0;top:0;bottom:0;width:18px;background:{col}"></div>
<div style="position:absolute;left:72px;top:64px">
 <div class="nw" style="font-size:64px;font-weight:900">{i.get('when') or '回顧'}</div>
 <div style="font-family:Chakra;font-size:44px;color:{accent if R.contrast(accent) >= 4.5 else '#ffffff'};letter-spacing:3px;margin-top:6px">{_date(i['date'])}</div></div>
<div class="nw" style="position:absolute;left:60px;top:250px;font-family:Anton;font-size:{440 if len(big) <= 2 else 250}px;line-height:1.05;color:{col}">{big}<span class="sans" style="font-size:110px;font-weight:900;color:#fff;margin-left:20px">{unit}</span></div>
<div style="position:absolute;left:72px;right:72px;top:716px">
 <div class="nw" style="font-size:{R.fit(who, 104, 930)}px;font-weight:900;line-height:1.15">{who}</div>
 <div class="nw" style="font-size:{R.fit(i['text'].split('，')[0], 52, 930)}px;font-weight:700;color:{col};margin-top:10px">{i['text'].split('，')[0]}</div></div>
<div style="position:absolute;left:72px;right:72px;top:968px;display:flex;gap:20px">{line}</div>
<div class="nw" style="position:absolute;left:72px;top:1146px;display:flex;align-items:center;gap:22px">
 {badge(f['winner'])}<span style="font-family:Anton;font-size:64px">{f['winner_score']}<span style="color:#7d818c"> - </span>{f['loser_score']}</span>{badge(f['loser'])}</div>
<div class="nw" style="position:absolute;left:72px;top:1256px;font-size:30px;color:#b9bcc6">{f.get('venue') or ''}</div>
{R.league_tab(league, _date(i['date']).split('.', 1)[1].replace('.', '/'))}
<div class="nw" style="position:absolute;right:56px;bottom:44px;font-family:Chakra;font-size:30px">@pro_sport.taiwan</div></div>"""


def caption(i):
    f = i["facts"]
    tag = LEAGUES[i["league"]]
    head = f"{i.get('when') or '回顧'}（{_date(i['date'])}）"
    return (f"{head}\n{i['title']}。\n{i['text'].split('，')[0]}\n\n"
            f"{f['winner']} {f['winner_score']}-{f['loser_score']} {f['loser']}\n\n#{tag} #台灣運動 #{f['winner']} #{f['loser']}\n")


def render(idea, out_dir):
    out = pathlib.Path(out_dir)
    paths = D.shoot([(f"history-{idea['league']}-{idea['date'].replace('-', '')}-{idea['kind']}", slide(idea))], out)
    (out / "caption.txt").write_text(caption(idea), encoding="utf-8")
    return paths


if __name__ == "__main__":
    print("\n".join(render(json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")), sys.argv[2])))
