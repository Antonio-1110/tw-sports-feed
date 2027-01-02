"""
Upcoming-game kit for the weekly Meta Business Suite session.

  python preview.py ../fixtures/upcoming_week.json week_out https://USER.github.io/REPO

Writes into week_out/:
  stories/tpbl-YYYYMMDD-<away>-vs-<home>.png      1080x1920 story preview (the live story is re-rendered with fresh
                             data and published automatically 22 h before tip-off: pipeline.py storypub)
  site/g/<game_id>.html      per-game "add to calendar" page (linked from the bio page)
  site/games/<id>.ics, site/teams/<team>.ics, site/league.ics   calendar files (calendar_links.py)
  site/index.html            bio page: subscribe to a team's whole season + this week's games
  checklist.html             preview of this week's stories and when each one goes up
Upload week_out/site/ to GitHub Pages; the checklist and stories stay on your computer.
"""
import json, os, sys, pathlib, html, datetime as dt
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tpbl"))
import calendar_links as cal                     # noqa: E402
from narrative import zh_num                     # noqa: E402
from render import CSS, TEAM_STYLE, TEAM_PALETTE, fit, LEAGUE_THEME, monogram, short   # noqa: E402

sys.path.insert(0, str(HERE.parent))
import motion                                    # noqa: E402
import story_timing                              # noqa: E402  stories go up 22 h before tip-off
GAME_LENGTH = dt.timedelta(hours=2, minutes=30)
# What the story's link sticker opens:
#   "ics"  -> the game's .ics file directly (one tap, no extra page)   [default]
#   "page" -> a small page with Google + Apple buttons (fallback if .ics fails inside Instagram's browser)
STICKER_LINK = "page"  # Instagram's in-app browser hangs on .ics files, so stickers open a small game page  # stories go up at 10:00 on game day (earlier if the game starts before 13:00)


LEAGUE_LABEL = {"tpbl": "TPBL 例行賽", "plg": "PLG 例行賽", "tpvl": "TPVL 例行賽",
                "tvl-men": "企業排球聯賽 男子組", "tvl-women": "企業排球聯賽 女子組"}
PLG_PHASE_LABEL = {"playin": "PLG 季後挑戰賽", "playoffs": "PLG 季後賽", "finals": "PLG 總冠軍賽"}


def league_label(g):
    league = g.get("league", "tpbl")
    if league == "plg" and g.get("phase") in PLG_PHASE_LABEL:
        return PLG_PHASE_LABEL[g["phase"]]
    if g.get("phase") not in (None, "regular"):      # TPVL playoffs: no "例行賽"
        return league.upper()
    return LEAGUE_LABEL.get(league, "例行賽")


def team(g, side):
    return short(g, side)                       # (name, field colour, ink); jersey colours for 企業聯賽 teams


def start_of(g):
    return dt.datetime.fromisoformat(f"{g['date']}T{g['time']}")


def team_games_between(schedule, key, after, before, exclude_id):
    """Games of team `key` that start after `after` and before `before` (naive Taipei times)."""
    return [x for x in schedule if x["game_id"] != exclude_id
            and key in (x["home"]["key"], x["away"]["key"]) and after < start_of(x) < before]


def post_time(g, schedule, data_time):
    """When the story is published: story_timing.LEAD before tip-off. Returns (time, note); the note
    is always empty because the live story is rendered from data fetched at that moment."""
    return start_of(g) - story_timing.LEAD, ""


def is_next_game(g, side, schedule, from_time):
    """True if, from `from_time` on, this is the team's next game (so 'snap the streak' claims hold
    for as long as the story is up)."""
    return not team_games_between(schedule, g[side]["key"], from_time, start_of(g), g["game_id"])


def storylines(g, schedule=(), post=None):
    """Up to two 看點 lines. Earlier meetings never change; streak claims ('力拚止住四連敗') are used
    only if this game is the team's next game from the moment the story goes up."""
    out = []
    A, H = team(g, "away")[0], team(g, "home")[0]
    names = {g["away"]["key"]: A, g["home"]["key"]: H}
    h2h = g.get("h2h") or []
    if h2h:
        last = h2h[-1]
        wins = {}
        for m in h2h:
            wins[m["winner"]] = wins.get(m["winner"], 0) + 1
        if len(h2h) >= 2 and len(wins) == 1:
            w = next(iter(wins))
            out.append(f"本季第{zh_num(len(h2h) + 1)}度交手，{names[w]}前{zh_num(len(h2h))}戰全勝")
        else:
            mo, d = int(last["date"][5:7]), int(last["date"][8:10])
            out.append(f"本季第{zh_num(len(h2h) + 1)}度交手，{mo}/{d} {names[last['winner']]}以 "
                       f"{last['winner_pts']}–{last['loser_pts']} 勝出")
    else:
        out.append("兩隊本季首度交手")
    for side in ("away", "home"):
        f = g["form"][side]
        nm = names[g[side]["key"]]
        if post is not None and not is_next_game(g, side, schedule, post):
            prev = team_games_between(schedule, g[side]["key"], post, start_of(g), g["game_id"])[-1]
            opp_side = "home" if prev["away"]["key"] == g[side]["key"] else "away"
            opp = team(prev, opp_side)[0]
            if (start_of(g).date() - start_of(prev).date()).days == 1:
                out.append(f"{nm}背靠背作戰，前一天先對{opp}")
            else:
                out.append(f"{nm}連戰第二場，{start_of(prev):%-m/%-d} 先對{opp}")
            continue
        if f["streak_type"] == "L" and f["streak"] >= 3:
            verb = "拚" if nm.endswith("力") else "力拚"          # 義力拚止住…, not 義力力拚止住…
            out.append(f"{nm}{verb}止住{zh_num(f['streak'])}連敗")
        elif f["streak_type"] == "W" and f["streak"] >= 2:
            out.append(f"{nm}挑戰{zh_num(f['streak'] + 1)}連勝")
    if len(out) < 2:
        out.append(f"{A}對上{H}" if g.get("neutral") else f"{H}主場迎戰{A}")
    return out[:2]


def palette(g, side):
    k = g[side]["key"]
    return TEAM_PALETTE.get(k, [team(g, side)[1]])


def win_pct(f):
    n = f["wins"] + f["losses"]
    return f["wins"] / n if n else 0.5


def split_point(g, strength=40, lo=28, hi=72):
    """Where the away/home split sits (percent from the left): the better team by win
    percentage gets more of the background. Equal records -> 50."""
    d = win_pct(g["form"]["away"]) - win_pct(g["form"]["home"])
    return max(lo, min(hi, 50 + d * strength))


def split_background(g):
    """Away colours on the left, home on the right, split where split_point() says; each
    team's secondary colours run as bands along the diagonal so the full combination shows."""
    pa, ph = palette(g, "away"), palette(g, "home")
    mid = split_point(g)
    pos = mid - 4 * (len(pa) - 1)
    stops = [f"{pa[0]} 0 {pos:.1f}%"]
    for c in pa[1:]:
        stops.append(f"{c} {pos:.1f}% {pos + 4:.1f}%"); pos += 4
    pos = mid
    for c in reversed(ph[1:]):
        stops.append(f"{c} {pos:.1f}% {pos + 4:.1f}%"); pos += 4
    stops.append(f"{ph[0]} {pos:.1f}% 100%")
    return "linear-gradient(115deg," + ",".join(stops) + ")"


def stripe(colors, width=240, height=16):
    seg = width // len(colors)
    return "".join(f'<span style="display:inline-block;width:{seg}px;height:{height}px;background:{c};'
                   f'box-shadow:0 0 0 1px rgba(0,0,0,.25) inset"></span>' for c in colors)


def form_pills(f, light):
    cells = []
    for i, c in enumerate(f["last5"]):
        bg = light if c == "W" else "rgba(255,255,255,.14)"
        fg = "#0a0a0d" if c == "W" else "rgba(255,255,255,.7)"
        cells.append(f'<span data-a="pop:{1.1 + .1 * i:.1f}:.4" style="display:inline-block;width:58px;height:58px;line-height:58px;text-align:center;'
                     f'background:{bg};color:{fg};font-family:Chakra;font-weight:700;font-size:30px;margin-right:8px">{c}</span>')
    return "".join(cells)


def story_html(g, schedule=(), post=None, asof=None):
    a, h = team(g, "away"), team(g, "home")
    fa, fh = g["form"]["away"], g["form"]["home"]
    mo, d = int(g["date"][5:7]), int(g["date"][8:10])
    lines = storylines(g, schedule, post)
    asof_txt = f"（截至 {asof.month}/{asof.day}）" if asof else ""

    def side_block(st, f, side, pal):
        enter = "slideL" if side == "away" else "slideR"
        # nobody is at home in 企業聯賽: show the full team name there instead (two clubs are "台電")
        role = g[side]["name"] if g.get("neutral") else "客隊" if side == "away" else "主隊"
        return f"""<div data-a="{enter}:.2:.7" style="flex:1;background:rgba(10,10,13,.62);border-radius:28px;padding:30px 30px 34px">
 <div style="font-size:30px;color:rgba(255,255,255,.75);margin-bottom:6px">{role}</div>
 <div style="font-size:{fit(st[0], 140, 360)}px;font-weight:900;line-height:1.05;white-space:nowrap;text-shadow:0 4px 18px rgba(0,0,0,.45)">{st[0]}</div>
 <div style="margin:22px 0;line-height:0"><span style="display:inline-block;border:3px solid rgba(255,255,255,.55);line-height:0">{stripe(pal)}</span></div>
 <div style="font-size:40px;font-weight:700"><span data-a="count:.6:.8">{f['wins']}</span>勝<span data-a="count:.6:.8">{f['losses']}</span>敗<span style="font-size:24px;font-weight:400;color:rgba(255,255,255,.6)">{asof_txt}</span></div>
 <div style="font-size:24px;color:rgba(255,255,255,.55);margin:18px 0 10px">近況</div>
 <div>{form_pills(f, st[2])}</div></div>"""

    return f"""<div class="slide" style="width:1080px;height:1920px">
<div class="bg" data-a="split:.1:1.6" data-from="{50 - split_point(g)}" style="background:{split_background(g)}"></div>
<div class="bg" style="background:linear-gradient(180deg,rgba(10,10,13,.05) 0,rgba(10,10,13,.18) 45%,rgba(10,10,13,.82) 72%,rgba(10,10,13,.92) 100%)"></div>
<div class="streaks" data-a="drift:23" style="opacity:.10"></div>
<div style="position:absolute;left:56px;right:56px;top:250px;background:rgba(10,10,13,.66);border-radius:28px;padding:30px 34px 32px">
 <div style="display:inline-block;background:{LEAGUE_THEME.get(g.get("league", "tpbl"), ("", "#fff"))[1]};color:#0a0a0d;font-family:Chakra;font-weight:700;font-size:30px;letter-spacing:4px;padding:8px 20px">{league_label(g)}</div>
 <div style="margin-top:26px;display:flex;align-items:baseline;gap:24px">
  <span class="anton" style="font-size:160px;line-height:.9">{mo}/{d}</span>
  <span style="font-size:50px;font-weight:900">{g['weekday']}</span>
  <span class="anton" style="font-size:110px;line-height:.9;margin-left:auto">{g['time']}</span></div>
 <div style="font-size:36px;margin-top:18px;color:rgba(255,255,255,.85)">{g['venue']}</div>
</div>
<div style="position:absolute;left:56px;right:56px;top:690px;display:flex;gap:18px;align-items:stretch">
 {side_block(a, fa, 'away', palette(g, 'away'))}
 <div class="anton" data-a="slam:.75:.45" style="font-size:64px;align-self:center;width:120px;height:120px;border-radius:60px;background:#0a0a0d;
  display:flex;align-items:center;justify-content:center;flex:0 0 120px">VS</div>
 {side_block(h, fh, 'home', palette(g, 'home'))}
</div>
<div data-a="fadeUp:1.4:.5" style="position:absolute;left:72px;right:72px;top:1280px;border-top:3px solid rgba(255,255,255,.35);padding-top:28px">
 <div style="font-size:30px;font-weight:700;color:rgba(255,255,255,.6);margin-bottom:12px">看點</div>
 {''.join(f'<div data-a="wipe:{1.5 + .3 * i:.1f}:.6" style="font-size:{fit(t, 50, 936)}px;font-weight:900;line-height:1.45;white-space:nowrap">{html.escape(t)}</div>' for i, t in enumerate(lines))}
</div>
<div data-a="fadeUp:2.0:.5" style="position:absolute;left:72px;right:72px;top:1545px;background:rgba(10,10,13,.66);border-radius:28px;padding:22px 30px;text-align:center;white-space:nowrap">
 <span style="font-size:44px;font-weight:900">賽後第一時間看戰報</span>
 <span style="font-size:38px;font-weight:700;margin-left:18px;color:rgba(255,255,255,.85)">追蹤 @pro_sport.taiwan</span>
</div>
</div>"""


# --------------------------------------------------------------------------- web pages
PAGE_CSS = """body{margin:0;font-family:-apple-system,'PingFang TC','Noto Sans TC',sans-serif;background:#0a0a0d;color:#fff}
.wrap{max-width:520px;margin:0 auto;padding:28px 20px 48px}
h1{font-size:30px;margin:6px 0 4px}.muted{color:rgba(255,255,255,.65);font-size:15px;line-height:1.6}
a.btn{display:block;text-align:center;text-decoration:none;font-weight:700;font-size:18px;padding:16px;border-radius:14px;margin:12px 0;
background:#fff;color:#0a0a0d}a.btn.alt{background:transparent;color:#fff;border:1.5px solid rgba(255,255,255,.4)}
a.btn.hl{outline:3px solid #ffd877}.card{border:1px solid rgba(255,255,255,.15);border-radius:16px;padding:16px;margin:12px 0}
.row{display:flex;justify-content:space-between;gap:12px;align-items:center}.tag{font-size:13px;color:#0a0a0d;background:#ffd877;border-radius:6px;padding:2px 8px}"""

DETECT = r"""<script>
var ua=navigator.userAgent, ios=/iPhone|iPad|iPod/.test(ua), android=/Android/.test(ua);
var inapp=/Instagram|FBAN|FBAV|FB_IAB|Barcelona|Line\//i.test(ua);   // Instagram / Facebook / Threads / LINE built-in browsers
var apple=document.getElementById('apple'), ics=apple.getAttribute('data-ics');
if(inapp && ios){ apple.href='x-safari-'+ics; }              // reopen the .ics in Safari, which can add it to Calendar
else if(inapp && android){ apple.textContent='用 Chrome 開啟並加入行事曆'; apple.href='intent://'+ics.replace(/^https:\/\//,'')+'#Intent;scheme=https;package=com.android.chrome;end'; }
else if(ios){ location.replace(ics); }                         // real Safari: straight to the "add to Calendar" sheet
if(inapp){ document.getElementById('hint').style.display='block'; }
var b=document.getElementById((ios||!android)?'apple':'google'); if(b){b.classList.add('hl');b.parentNode.insertBefore(b,b.parentNode.querySelector('a.btn'));}
</script>"""


def game_page(g, base):
    a, h = team(g, "away")[0], team(g, "home")[0]
    mo, d = int(g["date"][5:7]), int(g["date"][8:10])
    extra = ""
    if g.get("ticket_url"):
        extra += f'<a class="btn alt" href="{html.escape(g["ticket_url"])}">購票</a>'
    if g.get("live_stream_url"):
        extra += f'<a class="btn alt" href="{html.escape(g["live_stream_url"])}">直播</a>'
    return f"""<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{a} vs {h}｜加入行事曆</title><style>{PAGE_CSS}</style></head><body><div class="wrap">
<div class="muted">TPBL 例行賽</div><h1>{a} vs {h}</h1>
<div class="muted">{mo}/{d} {g['weekday']} {g['time']}・{html.escape(g['venue'])}</div>
<div style="margin-top:22px">
<a class="btn" id="google" href="{html.escape(cal.google_url(g))}">加入 Google 日曆</a>
<a class="btn" id="apple" href="{base}/games/{cal.ics_name(g)}" data-ics="{base}/games/{cal.ics_name(g)}">加入 iPhone／Outlook 行事曆</a>
</div>
<div id="hint" class="muted" style="display:none;margin-top:14px">按鈕沒反應？點右上角「⋯」選「在外部瀏覽器開啟」再試一次。</div>{extra}
<div class="muted" style="margin-top:26px">想收到整季賽程？<a style="color:#ffd877" href="{base}/">訂閱球隊賽程</a></div>
</div>{DETECT}</body></html>"""


def bio_page(games, base):
    host = base.split("://")[-1]
    teams = []
    for key, (short, c1, c2) in TEAM_STYLE.items():
        teams.append(f"""<div class="card"><div class="row"><b style="font-size:20px"><span style="display:inline-block;width:12px;height:12px;background:{c2};margin-right:8px"></span>{short}</b></div>
<a class="btn alt" href="webcal://{host}/teams/{key}.ics">iPhone／Outlook 訂閱</a>
<a class="btn alt" href="https://calendar.google.com/calendar/r?cid=webcal://{host}/teams/{key}.ics">Google 日曆訂閱</a></div>""")
    week = "".join(
        f'<a class="card" style="display:block;color:#fff;text-decoration:none" href="{sticker_url(g, base)}"><div class="row">'
        f'<span>{int(g["date"][5:7])}/{int(g["date"][8:10])} {g["weekday"]} {g["time"]}</span><span class="tag">加入行事曆</span></div>'
        f'<div style="font-size:19px;font-weight:700;margin-top:6px">{team(g, "away")[0]} vs {team(g, "home")[0]}</div></a>'
        for g in games)
    return f"""<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>賽程行事曆</title><style>{PAGE_CSS}</style></head><body><div class="wrap">
<h1>訂閱球隊整季賽程</h1><div class="muted">訂閱一次，整季比賽自動出現在你的行事曆；賽程異動也會自動更新。</div>
{''.join(teams)}
<h1 style="margin-top:36px">本週比賽</h1><div class="muted">點比賽，加入單場行事曆</div>{week}
<a class="btn alt" style="margin-top:24px" href="webcal://{host}/league.ics">訂閱 TPBL 全部賽程</a>
</div></body></html>"""


def sticker_url(g, base, mode=None):
    mode = mode or STICKER_LINK
    return f"{base}/games/{cal.ics_name(g)}" if mode == "ics" else f"{base}/g/{cal.ics_name(g)[:-4]}.html"


def checklist(plan, base, story_dir):
    rows, later = [], []
    for g, post, note in plan:
        a, h = team(g, "away")[0], team(g, "home")[0]
        if note:
            later.append(f"<tr><td><b>{a} vs {h}</b></td><td>{g['date']} {g['time']}</td><td>{note}</td></tr>")
            continue
        link = sticker_url(g, base)
        rows.append(f"""<tr><td><img src="{story_dir}/{cal.ics_name(g)[:-4]}.png" width="135"></td>
<td><b>{a} vs {h}</b><br>{g['date']} {g['time']}<br>{html.escape(g['venue'])}</td>
<td><b>{post:%m/%d %H:%M}</b></td>
<td><code>{link}</code><br><button onclick="navigator.clipboard.writeText('{link}')">複製連結</button></td>
<td>加入行事曆</td><td><input type="checkbox"></td></tr>""")
    return f"""<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="utf-8"><title>限動排程</title>
<style>body{{font-family:-apple-system,'Noto Sans TC',sans-serif;margin:24px}}td,th{{border-bottom:1px solid #ddd;padding:10px;vertical-align:top;text-align:left}}
code{{font-size:12px}}</style></head><body>
<h2>本週限動（自動發布）</h2>
<p>每則限動在開賽前 22 小時自動發布，圖片當下用最新戰績重新產生；下方為預覽。若想加連結貼圖，可自行在 Instagram 補發。</p>
<table><tr><th>圖片</th><th>比賽</th><th>發布時間</th><th>連結</th><th>貼圖文字</th><th>完成</th></tr>{''.join(rows)}</table>
{("<h3>下次批次</h3><table>" + "".join(later) + "</table>") if later else ""}
</body></html>"""


def build(games_path, out, base, data_time=None):
    """`data_time`: when the records/form in the input were fetched (run this right after fetching).
    Every story only states things that stay true from its post time until tip-off."""
    games = json.loads(pathlib.Path(games_path).read_text(encoding="utf-8"))
    data_time = data_time or dt.datetime.now()
    os.makedirs(f"{out}/stories", exist_ok=True)
    cal.write_outputs(games, f"{out}/site", base)
    if STICKER_LINK == "page":
        os.makedirs(f"{out}/site/g", exist_ok=True)
        for g in games:
            pathlib.Path(f"{out}/site/g/{cal.ics_name(g)[:-4]}.html").write_text(game_page(g, base), encoding="utf-8")
    pathlib.Path(f"{out}/site/index.html").write_text(bio_page(games, base), encoding="utf-8")
    games_up = [g for g in games if start_of(g) > data_time]          # games not yet started
    plan = [(g, *post_time(g, games, data_time)) for g in games_up]
    pathlib.Path(f"{out}/checklist.html").write_text(checklist(plan, base, "stories"), encoding="utf-8")
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        for g, post, note in plan:
            if note:
                continue
            body = story_html(g, games, post, asof=data_time)
            pg.set_content(f"<html><head><meta charset=utf-8><style>{CSS}body{{height:1920px}}</style></head><body>{body}</body></html>")
            pg.wait_for_timeout(150)
            pg.screenshot(path=f"{out}/stories/{cal.ics_name(g)[:-4]}.png")
        b.close()
    return plan


def render_live(items, now, out_dir, published=()):
    """Render the stories that are due now (story_timing.plan) from fresh data: a JPEG and, unless
    STORY_VIDEO=off, the moving version next to it (.mp4). The JPEG is the fallback if the video fails.
    Returns (rendered [(game, path)], held [(game, note)])."""
    from PIL import Image
    due, held = story_timing.plan(items, now, {str(x) for x in published})
    return _render(due, items, now, out_dir, Image), held


def _render(due, items, now, out_dir, Image):
    out_dir = pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    done = []
    if not due:
        return done
    video = os.environ.get("STORY_VIDEO", "").strip().lower() not in ("off", "false", "0", "no")
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        for g, _ in due:
            try:
                body = story_html(g, items, now, asof=now)
                doc = f"<html><head><meta charset=utf-8><style>{CSS}body{{height:1920px}}</style></head><body>{body}</body></html>"
                pg.set_content(doc)
                pg.wait_for_timeout(150)
                png = out_dir / f"{cal.ics_name(g)[:-4]}.png"
                pg.screenshot(path=str(png))
                jpg = png.with_suffix(".jpg")
                Image.open(png).convert("RGB").save(jpg, quality=92)
                png.unlink()
                mp4 = png.with_suffix(".mp4")
                mp4.unlink(missing_ok=True)
                if video:
                    try:
                        motion.film(pg, doc, mp4, size=(1080, 1920), loop=False)
                    except Exception as e:  # noqa: BLE001  the still story must go out even if filming fails
                        mp4.unlink(missing_ok=True)
                        print("story video failed, the still will be posted:", jpg.stem, str(e)[:200])
            except Exception as e:  # noqa: BLE001  one bad story must not stop the others
                print("story failed (retried next run):", g["game_id"], repr(e)[:300])
                continue
            done.append((g, jpg))
        b.close()
    return done


if __name__ == "__main__":
    plan = build(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "https://YOUR_USER.github.io/tw-sports",
                 data_time=dt.datetime.fromisoformat(sys.argv[4]) if len(sys.argv) > 4 else None)
    for g, post, note in plan:
        print(g["game_id"], g["date"], g["time"], f"post {post:%m/%d %H:%M}" if not note else note)
