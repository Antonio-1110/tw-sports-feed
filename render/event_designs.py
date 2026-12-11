"""
National-team / international event posts (中華隊 matches and medals).

These posts are rare and special, so they get their own look (deep blue + red national-team
theme, a 「國際賽」 league bar) instead of joining the rotating league covers.

Input is a small spec written by hand in a GitHub issue comment (see events.py), e.g.

    /result 中華隊 5:3 日本
    賽事: 2027 世界12強賽
    階段: 預賽A組
    項目: 棒球
    日期: 2027-11-08
    焦點: 林昱珉 6局無失分
    戰績: 日本 2-0; 中華隊 1-1; 韓國 1-1; 澳洲 0-2
    下一戰: 11/10 18:30 韓國 @台北大巨蛋

    /medal 金 戴資穎 女子單打
    賽事: 2026 世界羽聯年終賽
    日期: 2026-12-20
    比分: 21-18 21-15
"""
from __future__ import annotations

import datetime as dt
import os
import re

import designs as D
import render as R

NAVY, RED, WHITE = "#0b2e6b", "#d7262e", "#ffffff"
OPP = "#5b6270"                     # opponents are neutral grey: the post is about Taiwan
TW_NAMES = re.compile(r"中華|台灣|臺灣|Taiwan|TPE|Chinese Taipei", re.I)
MEDAL = {"金": ("#f2c230", "#7a5a00", "GOLD"), "銀": ("#c9ced6", "#4a5160", "SILVER"), "銅": ("#d08a4c", "#6b3a12", "BRONZE")}
WEEK = "一二三四五六日"

KEYS = {"賽事": "event", "階段": "stage", "項目": "sport", "日期": "date", "焦點": "detail", "戰績": "standings",
        "下一戰": "next", "標題": "head", "比分": "games", "地點": "venue"}


class SpecError(ValueError):
    pass


def parse(text):
    """Turn an issue comment into a spec dict. Raises SpecError with a message in Chinese."""
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if not lines:
        raise SpecError("空白留言")
    first = lines[0]
    spec = {}
    m = re.match(r"^/result\s+(.+?)\s+(\d+)\s*[:：比-]\s*(\d+)\s+(.+)$", first)
    if m:
        a, sa, sb, b = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
        if TW_NAMES.search(b) and not TW_NAMES.search(a):
            a, sa, sb, b = b, sb, sa, a              # Taiwan always stored as "tw"
        spec.update(kind="match", tw={"name": a, "score": sa}, opp={"name": b, "score": sb})
    else:
        m = re.match(r"^/medal\s+([金銀銅])牌?\s+(.+?)(?:\s+(\S+))?$", first)
        if not m:
            raise SpecError("第一行要是「/result 中華隊 5:3 日本」或「/medal 金 選手 項目」")
        spec.update(kind="medal", medal=m.group(1), athlete=m.group(2), category=m.group(3) or "")
    for ln in lines[1:]:
        k, _, v = ln.replace("：", ":").partition(":")
        k = k.strip()
        if k in KEYS and v.strip():
            spec[KEYS[k]] = v.strip()
    for need in ("event", "date"):
        if need not in spec:
            raise SpecError(f"缺少「{[k for k, v in KEYS.items() if v == need][0]}:」這一行")
    try:
        dt.date.fromisoformat(spec["date"])
    except ValueError:
        raise SpecError("日期格式要是 2027-11-08")
    if "standings" in spec:
        rows = []
        for part in re.split(r"[;；]", spec["standings"]):
            mm = re.match(r"^\s*(.+?)\s+(\d+)\s*-\s*(\d+)\s*$", part)
            if not mm:
                raise SpecError(f"戰績格式看不懂：「{part.strip()}」，要像「日本 2-0」")
            rows.append([mm.group(1), int(mm.group(2)), int(mm.group(3))])
        spec["standings"] = rows
    if "next" in spec:
        mm = re.match(r"^(\S+(?:\s+\d{1,2}:\d{2})?)\s+(.+?)(?:\s*@\s*(.+))?$", spec["next"])
        if not mm:
            raise SpecError("下一戰格式要像「11/10 18:30 韓國 @台北大巨蛋」")
        spec["next"] = {"when": mm.group(1), "opp": mm.group(2), "venue": mm.group(3) or ""}
    return spec


def headline(spec):
    if spec.get("head"):
        return spec["head"]
    if spec["kind"] == "medal":
        return f"{spec['athlete']}{spec['category']}奪{spec['medal']}"
    tw, op = spec["tw"], spec["opp"]
    if tw["score"] > op["score"]:
        return f"{tw['name']}{tw['score']}比{op['score']}擊敗{op['name']}"
    if tw["score"] < op["score"]:
        return f"{tw['name']}{tw['score']}比{op['score']}不敵{op['name']}"
    return f"{tw['name']}{tw['score']}比{op['score']}戰平{op['name']}"


def _date_bits(spec):
    d = dt.date.fromisoformat(spec["date"])
    return f"{d.month}/{d.day}（{WEEK[d.weekday()]}）"


def bar(spec):
    sport = spec.get("sport", "")
    label = "國際賽" + (f"・{sport}" if sport else "")
    return f"""<div style="position:absolute;left:0;right:0;top:0;height:16px;background:{NAVY};z-index:30"></div>
<div style="position:absolute;left:0;right:0;top:16px;height:6px;background:{RED};z-index:30"></div>
<div style="position:absolute;left:0;right:0;bottom:0;height:{D.BAR}px;background:{NAVY};border-top:8px solid {RED};z-index:30;
 display:flex;align-items:center;justify-content:space-between;padding:0 48px;color:#fff">
 <div style="display:flex;align-items:baseline;gap:26px">
  <span class="sans nw" style="font-weight:900;font-size:{R.fit(label, 58, 420)}px;color:#fff">{label}</span>
  <span class="sans nw" style="font-size:38px;font-weight:700;opacity:.9">{_date_bits(spec)}</span></div>
 <span class="nw" style="font-family:Chakra;font-size:32px;opacity:.9">@pro_sport.taiwan</span></div>"""


def event_title(spec):
    stage = f"　{spec['stage']}" if spec.get("stage") else ""
    return f"""<div class="sans nw" style="font-size:{R.fit(spec['event'] + stage, 44, 980)}px;font-weight:700;color:#cfd8ea">{spec['event']}<span style="color:#fff">{stage}</span></div>"""


# ---------------------------------------------------------------- match result cover
def match_cover(spec):
    tw, op = spec["tw"], spec["opp"]
    won = tw["score"] > op["score"]
    tag = "勝" if won else ("敗" if tw["score"] < op["score"] else "和")
    tagc = RED if won else "#8b93a3"
    nd = max(len(str(tw["score"])), len(str(op["score"])))
    big = 300 if nd < 2 else 240
    head = headline(spec)
    row = lambda t, colour, side, dim: f"""<div data-team="{side}" style="display:flex;align-items:center;justify-content:space-between;
 padding:18px 44px;background:{colour};{'opacity:.72;' if dim else ''}">
 <span class="sans nw" style="font-size:{R.fit(t['name'], 120, 620)}px;font-weight:900;color:#fff">{t['name']}</span>
 <span style="font-family:Anton;font-size:{big}px;line-height:1;color:#fff">{t['score']}</span></div>"""  # noqa: E731
    detail = f"""<div class="sans nw" style="font-size:{max(38, R.fit(spec['detail'], 44, 980))}px;margin-top:14px;color:#dbe3f3">★ {spec['detail']}</div>""" if spec.get("detail") else ""
    return f"""<div class="slide" style="background:#06142f">
<div class="bg" style="background:radial-gradient(ellipse at 20% 0%,#1d4a9e 0,transparent 55%),radial-gradient(ellipse at 100% 100%,#5a0f17 0,transparent 50%),#06142f"></div>
<div class="bg" style="background:repeating-linear-gradient(115deg,rgba(255,255,255,.035) 0 3px,transparent 3px 26px)"></div>
<div style="position:absolute;left:48px;right:48px;top:56px;display:flex;align-items:center;gap:22px">
 <span class="sans" style="background:{tagc};color:#fff;font-size:56px;font-weight:900;padding:4px 26px">{tag}</span>
 <span style="font-family:Oswald;font-size:46px;letter-spacing:10px;color:#fff">FINAL · 終場</span></div>
<div style="position:absolute;left:48px;right:48px;top:150px">{event_title(spec)}</div>
<div style="position:absolute;left:0;right:0;top:240px;display:flex;flex-direction:column;gap:16px">
 {row(tw, NAVY if won else '#1b2f57', 'tw', False)}{row(op, OPP, 'opp', True)}</div>
<div style="position:absolute;left:0;top:240px;width:22px;height:{2 * (big + 36) + 16}px;background:{RED}"></div>
<div style="position:absolute;left:48px;right:48px;top:{240 + 2 * (big + 36) + 70}px">
 <div class="sans nw" style="font-size:{R.fit(head, 88, 984)}px;font-weight:900;color:#fff">{head}</div>{detail}</div>
{bar(spec)}</div>"""


# ---------------------------------------------------------------- medal cover
def medal_cover(spec):
    face, ink, word = MEDAL[spec["medal"]]
    head = headline(spec)
    games = f"""<div style="font-family:Oswald;font-size:56px;color:#fff;margin-top:18px;letter-spacing:2px">{spec['games']}</div>""" if spec.get("games") else ""
    return f"""<div class="slide" style="background:#06142f">
<div class="bg" style="background:radial-gradient(circle at 50% 34%,{face}55 0,transparent 45%),#06142f"></div>
<div class="bg" style="background:repeating-conic-gradient(from 0deg at 50% 34%,rgba(255,255,255,.05) 0 6deg,transparent 6deg 18deg)"></div>
<div style="position:absolute;left:48px;right:48px;top:56px">{event_title(spec)}</div>
<div data-team="tw" style="position:absolute;left:50%;top:150px;width:440px;height:440px;margin-left:-220px;border-radius:50%;
 background:radial-gradient(circle at 35% 30%,#fff8 0,{face} 38%,{ink} 100%);box-shadow:0 0 0 18px {face}55,0 30px 80px rgba(0,0,0,.5);
 display:flex;flex-direction:column;align-items:center;justify-content:center">
 <div class="sans" style="font-size:190px;font-weight:900;line-height:1;color:{ink}">{spec['medal']}</div>
 <div style="font-family:Oswald;font-size:48px;letter-spacing:12px;color:{ink}">{word}</div></div>
<div style="position:absolute;left:300px;top:560px;width:120px;height:160px;background:{RED};transform:skewX(-12deg);z-index:-1"></div>
<div style="position:absolute;left:48px;right:48px;top:660px;text-align:center">
 <div class="sans nw" style="font-size:{R.fit(spec['athlete'], 130, 984)}px;font-weight:900;color:#fff">{spec['athlete']}</div>
 <div class="sans nw" style="font-size:56px;font-weight:700;color:{face};margin-top:6px">{spec.get('category', '')}</div>
 {games}
 <div class="sans nw" style="font-size:{max(38, R.fit(head, 60, 984))}px;font-weight:900;color:#fff;margin-top:30px">{head}</div></div>
{bar(spec)}</div>"""


# ---------------------------------------------------------------- group standings
def standings_slide(spec):
    rows = spec.get("standings")
    if not rows:
        return None
    n = len(rows)
    rh = max(90, min(130, 760 // n))
    body = ""
    for i, (name, w, l) in enumerate(rows, 1):
        tw = bool(TW_NAMES.search(name))
        body += f"""<div {'data-team="tw" ' if tw else ''}style="display:flex;align-items:center;height:{rh}px;padding:0 30px;margin-bottom:8px;
 background:{NAVY if tw else 'rgba(255,255,255,.06)'};border-left:16px solid {RED if tw else 'transparent'}">
 <span style="font-family:Oswald;font-size:52px;width:90px;color:{'#fff' if tw else '#8b93a3'}">{i}</span>
 <span class="sans nw" style="flex:1;font-size:60px;font-weight:900;color:#fff">{name}</span>
 <span style="font-family:Oswald;font-size:60px;color:#fff">{w}<span style="opacity:.5"> 勝 </span>{l}<span style="opacity:.5"> 敗</span></span></div>"""
    title = (spec.get("stage") or "分組") + " 戰績"
    return f"""<div class="slide" style="background:#06142f">
<div style="position:absolute;left:48px;right:48px;top:56px">{event_title(spec)}
 <div class="sans nw" style="font-size:84px;font-weight:900;color:#fff;margin-top:10px">{title}</div></div>
<div style="position:absolute;left:48px;right:48px;top:290px">{body}</div>
{bar(spec)}</div>"""


# ---------------------------------------------------------------- next match
def next_slide(spec):
    nx = spec.get("next")
    if not nx:
        return None
    return f"""<div class="slide" style="background:{NAVY}">
<div class="bg" style="background:linear-gradient(160deg,{NAVY} 0 60%,{RED} 60.3%)"></div>
<div style="position:absolute;left:48px;right:48px;top:56px">{event_title(spec)}</div>
<div class="sans" style="position:absolute;left:48px;top:170px;font-size:110px;font-weight:900;color:#fff">下一戰</div>
<div style="position:absolute;left:48px;right:48px;top:360px;background:#fff;color:#111;padding:40px 44px;box-shadow:16px 16px 0 rgba(0,0,0,.35)">
 <div style="font-family:Oswald;font-size:120px;line-height:1;color:{NAVY}">{nx['when']}</div>
 <div class="sans nw" style="font-size:{R.fit('中華隊 vs ' + nx['opp'], 100, 900)}px;font-weight:900;margin-top:26px">
  <span data-team="tw" style="color:{NAVY}">中華隊</span> <span style="color:#999">vs</span> <span style="color:{OPP}">{nx['opp']}</span></div>
 {f'<div class="sans nw" style="font-size:44px;margin-top:20px;color:#444">{nx["venue"]}</div>' if nx['venue'] else ''}</div>
<div class="sans nw" style="position:absolute;left:48px;right:48px;top:960px;font-size:46px;font-weight:700;color:#fff">一起為中華隊加油！</div>
{bar(spec)}</div>"""


def slides(spec):
    first = match_cover(spec) if spec["kind"] == "match" else medal_cover(spec)
    return [s for s in (first, standings_slide(spec), next_slide(spec)) if s]


def caption(spec):
    head = headline(spec)
    lines = [head, f"{spec['event']}{('　' + spec['stage']) if spec.get('stage') else ''}"]
    if spec.get("detail"):
        lines.append(spec["detail"])
    if spec.get("games"):
        lines.append(f"比分 {spec['games']}")
    if spec.get("next"):
        nx = spec["next"]
        lines.append(f"下一戰：{nx['when']} vs {nx['opp']}" + (f"（{nx['venue']}）" if nx["venue"] else ""))
    tags = ["中華隊", "台灣加油"] + ([spec["sport"]] if spec.get("sport") else [])
    return "\n".join(lines) + "\n\n" + " ".join("#" + t for t in tags)


def slug(spec):
    who = spec["opp"]["name"] if spec["kind"] == "match" else spec["athlete"]
    base = f"intl-{spec['date'].replace('-', '')}-{spec['kind']}-{who}"
    return re.sub(r"[^\w\-]+", "", base)


def render_event(spec, out_dir):
    from playwright.sync_api import sync_playwright
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1080, "height": 1350})
        for n, html in enumerate(slides(spec), 1):
            pg.set_content(f"<!DOCTYPE html><html><head><meta charset=utf-8><style>{D.CSS}</style></head><body>{html}</body></html>")
            pg.wait_for_timeout(150)
            p = os.path.join(out_dir, f"{slug(spec)}_{n:02d}.png")
            pg.screenshot(path=p)
            paths.append(p)
        b.close()
    return paths
