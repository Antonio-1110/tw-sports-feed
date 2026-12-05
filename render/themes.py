"""
Two extra layouts so the feed doesn't look identical every day.
  paper  — light editorial look, serif headlines, lead-tracker chart on every slide
  poster — full-bleed team colour, giant numbers, white stat card
Both use the same data and narrative headlines as the original 'split' layout.
"""
import narrative
from render import short, fit, leader_colors

SERIF = "'Noto Serif CJK TC','Noto Serif CJK SC',serif"


def lead_tracker(r, upto=None, width=952, height=200, light=True):
    """Bar per period: how far the eventual winner led (up) or trailed (down) at the end of it.
    `upto` highlights one period (quarter slides); others fade."""
    win = "away" if r["away_score"] > r["home_score"] else "home"
    lose = "home" if win == "away" else "away"
    wc, lc = short(r, win)[1], short(r, lose)[1]
    margins = [p[f"{win}_total"] - p[f"{lose}_total"] for p in r["periods"]]
    top = max(max(abs(m) for m in margins), 1)
    n = len(margins)
    slot = width / n
    bw = min(110, slot * 0.6)
    mid = height / 2
    ink = "#111" if light else "#fff"
    faint = "rgba(0,0,0,.35)" if light else "rgba(255,255,255,.4)"
    bars = []
    for k, (m, p) in enumerate(zip(margins, r["periods"])):
        h = abs(m) / top * (mid - 30)
        x = k * slot + (slot - bw) / 2
        y = mid - h if m > 0 else mid
        col = wc if m > 0 else lc if m < 0 else "#999"
        op = 1 if (upto is None or k == upto) else 0.25
        lab = f"+{m}" if m > 0 else (str(m) if m < 0 else "平")
        ly = y - 10 if m >= 0 else y + h + 30
        bars.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{bw:.0f}" height="{max(h, 3):.0f}" fill="{col}" opacity="{op}"/>'
                    f'<text x="{x + bw / 2:.0f}" y="{ly:.0f}" text-anchor="middle" font-size="26" font-family="Anton" fill="{ink}" opacity="{op}">{lab}</text>'
                    f'<text x="{x + bw / 2:.0f}" y="{height + 34}" text-anchor="middle" font-size="22" font-family="Chakra" fill="{faint}">{p["label"]}</text>')
    return (f'<svg width="{width}" height="{height + 44}" viewBox="0 0 {width} {height + 44}">'
            f'<line x1="0" y1="{mid}" x2="{width}" y2="{mid}" stroke="{faint}" stroke-width="2"/>{"".join(bars)}</svg>'
            f'<div style="font-size:22px;color:{faint};margin-top:6px">各節結束時 {short(r, win)[0]} 的領先（＋）或落後（－）分數</div>')


# ----------------------------------------------------------------------------- paper
PAPER_BG = "#f2eee5"


def paper_frame(body, label, right=""):
    return f"""<div class="slide" style="background:{PAPER_BG};color:#111">
<div style="position:absolute;left:64px;right:64px;top:56px;display:flex;justify-content:space-between;align-items:center;
 border-bottom:3px solid #111;padding-bottom:18px;font-family:Chakra;font-size:26px;letter-spacing:4px">
 <span style="background:#111;color:{PAPER_BG};padding:4px 16px">{label}</span><span>{right}</span></div>
{body}</div>"""


def paper_cover(r):
    head, sub = narrative.cover_headline(r)
    rows = ""
    win = "away" if r["away_score"] > r["home_score"] else "home"
    for s in ("away", "home"):
        st = short(r, s)
        dim = "" if s == win else "opacity:.38"
        rows += f"""<div style="display:flex;align-items:center;justify-content:space-between;{dim}">
 <div style="display:flex;align-items:center;gap:22px"><div style="width:44px;height:44px;background:{st[1]}"></div>
 <div style="font-size:80px;font-weight:900">{st[0]}</div></div>
 <div class="anton" style="font-size:170px;line-height:1">{r[s + '_score']}</div></div>"""
    att = f" · 觀眾 {r['attendance']:,} 人" if r.get("attendance") else ""
    body = f"""<div style="position:absolute;left:64px;right:64px;top:150px">
 <div style="font-family:{SERIF};font-weight:900;font-size:{fit(head, 104)}px;line-height:1.15;white-space:nowrap">{head}</div>
 <div style="font-size:{fit(sub, 34)}px;white-space:nowrap;margin-top:14px;color:#555">{sub}</div></div>
<div style="position:absolute;left:64px;right:64px;top:400px">{rows}</div>
<div style="position:absolute;left:64px;right:64px;top:850px">{lead_tracker(r)}</div>
<div style="position:absolute;left:64px;right:64px;bottom:48px;display:flex;justify-content:space-between;font-size:24px;color:#555;
 border-top:2px solid #111;padding-top:18px"><span>{r['venue']}{att}</span><span class="brand" style="color:#111">@pro_sport.taiwan　滑看半場與數據 →</span></div>"""
    return paper_frame(body, "FINAL", f"{r.get('league_label', 'TPBL')} · {r['date'].replace('-', '.')}")


def paper_quarter(r, i):
    p = r["periods"][i]
    head, sub, accent = narrative.period_headline(r, i)
    st = short(r, accent)
    a, h = short(r, "away"), short(r, "home")
    last = i == len(r["periods"]) - 1
    tot_label = "終場比分" if last else ("半場總比分" if p["label"] == "Q2" else narrative.zh_period(p["label"]) + "結束總比分")
    tops = [(short(r, s), t) for s in ("away", "home") for t in p["top_scorers"][s][:1]]
    star = max(tops, key=lambda x: x[1]["pts"]) if tops else None
    star_html = ""
    if star:
        ss, t = star
        star_html = f"""<div style="display:flex;align-items:center;gap:30px;border-top:2px solid #111;padding-top:26px">
 <div style="font-size:30px;font-weight:700;writing-mode:vertical-rl;letter-spacing:6px;color:{ss[1]}">本節得分王</div>
 <div style="display:flex;align-items:baseline;color:{ss[1]}"><span class="anton" style="font-size:150px;line-height:.85">{t['pts']}</span>
 <span style="font-size:50px;font-weight:900;margin-left:6px">分</span></div>
 <div><div style="font-family:{SERIF};font-size:70px;font-weight:900">{t['name']}</div>
 <div style="font-size:28px;color:#666">{ss[0]} · 背號 {t['number']}</div></div></div>"""
    lab = "font-size:34px;font-weight:700;color:#666;margin-bottom:12px"
    total_html = "" if i == 0 else f"""<div style="border-left:2px solid #111;padding-left:36px"><div style="{lab}">{tot_label}</div>
    <div class="anton" style="font-size:130px;line-height:.95">{p['away_total']}<span style="color:#bbb"> : </span>{p['home_total']}</div></div>"""
    body = f"""<div style="position:absolute;left:64px;right:64px;top:150px;bottom:110px;display:flex;flex-direction:column">
 <div>
  <div style="font-family:{SERIF};font-weight:900;font-size:{fit(head, 100)}px;line-height:1.15;white-space:nowrap">{head}</div>
  <div style="font-size:{fit(sub, 38)}px;white-space:nowrap;margin-top:16px;font-weight:700;color:{st[1]}">{sub}</div></div>
 <div style="flex:1;display:flex;flex-direction:column;justify-content:center">
  <div style="display:flex;gap:44px;align-items:flex-start">
   <div><div style="{lab}">{narrative.zh_period(p['label'])}比分</div>
    <div class="anton" style="font-size:130px;line-height:.95"><span style="color:{a[1]}">{p['away_pts']}</span><span style="color:#bbb"> : </span><span style="color:{h[1]}">{p['home_pts']}</span></div>
    <div style="font-size:28px;margin-top:6px"><span style="color:{a[1]}">{a[0]}</span>　<span style="color:{h[1]}">{h[0]}</span></div></div>
   {total_html}</div>
  <div style="margin-top:44px">{lead_tracker(r, upto=i, height=150)}</div></div>
 {star_html}
</div>
<div class="brand" style="position:absolute;bottom:56px;right:64px;font-size:22px;color:#111;opacity:.5">@pro_sport.taiwan</div>"""
    return paper_frame(body, p["label"])


# ---------------------------------------------------------------------------- poster
def poster_cover(r):
    head, sub = narrative.cover_headline(r)
    win = "away" if r["away_score"] > r["home_score"] else "home"
    lose = "home" if win == "away" else "away"
    W, L = short(r, win), short(r, lose)
    att = f" · 觀眾 {r['attendance']:,} 人" if r.get("attendance") else ""
    A, H = short(r, "away")[1], short(r, "home")[1]
    return f"""<div class="slide" style="background:linear-gradient(115deg,{A} 0 50%,{H} 50% 100%)">
<div class="bg" style="background:linear-gradient(160deg,rgba(255,255,255,.12) 0 38%,transparent 38% 100%)"></div>
<div class="streaks" style="opacity:.08"></div>
<div style="position:absolute;left:0;right:0;top:0;height:120px;background:#0a0a0d;display:flex;align-items:center;justify-content:space-between;padding:0 64px;
 font-family:Chakra;font-size:28px;letter-spacing:4px"><span>FINAL</span><span>{r.get('league_label', 'TPBL')} · {r['date'].replace('-', '.')}</span></div>
<div style="position:absolute;left:64px;right:64px;top:170px">
 <div style="display:inline-block;background:#0a0a0d;padding:10px 24px;font-size:{fit(head, 84, 900)}px;font-weight:900;white-space:nowrap">{head}</div>
 <div style="font-size:{fit(sub, 34)}px;white-space:nowrap;margin-top:20px;font-weight:700">{sub}</div></div>
<div style="position:absolute;left:52px;top:400px;line-height:.82">
 <div style="display:flex;align-items:flex-end;gap:28px"><span class="anton" style="font-size:330px">{r[win + '_score']}</span>
  <span style="font-size:76px;font-weight:900;padding-bottom:30px">{W[0]}</span></div>
 <div style="display:flex;align-items:flex-end;gap:28px;margin-top:20px"><span class="anton" style="font-size:330px;color:transparent;-webkit-text-stroke:5px rgba(255,255,255,.85)">{r[lose + '_score']}</span>
  <span style="font-size:76px;font-weight:900;padding-bottom:30px;opacity:.8">{L[0]}</span></div></div>
<div style="position:absolute;left:64px;right:64px;bottom:48px;display:flex;justify-content:space-between;font-size:24px;
 border-top:2px solid rgba(255,255,255,.5);padding-top:18px"><span>{r['venue']}{att}</span><span class="brand">@pro_sport.taiwan　滑看半場與數據 →</span></div></div>"""


def poster_quarter(r, i):
    p = r["periods"][i]
    head, sub, accent = narrative.period_headline(r, i)
    st = short(r, accent)
    a, h = short(r, "away"), short(r, "home")
    last = i == len(r["periods"]) - 1
    tot_label = "終場比分" if last else ("半場總比分" if p["label"] == "Q2" else narrative.zh_period(p["label"]) + "結束總比分")
    tops = [(short(r, s), t) for s in ("away", "home") for t in p["top_scorers"][s][:1]]
    star = max(tops, key=lambda x: x[1]["pts"]) if tops else None
    total_row = "" if i == 0 else f"""<div style="display:flex;justify-content:space-between;align-items:center"><span style="font-size:34px;font-weight:700;color:#777">{tot_label}</span>
  <span class="anton" style="font-size:84px;line-height:1"><span style="color:{a[1]}">{p['away_total']}</span> : <span style="color:{h[1]}">{p['home_total']}</span></span></div>"""
    sep = "" if i == 0 else "border-top:2px solid #e5e5e5;padding-top:24px;margin-top:24px"
    card = ""
    if star:
        ss, t = star
        card = f"""<div style="display:flex;align-items:center;gap:26px;{sep}">
 <div style="font-size:28px;font-weight:700;color:{ss[1]};width:80px;line-height:1.2">本節<br>得分王</div>
 <div style="display:flex;align-items:baseline;color:{ss[1]}"><span class="anton" style="font-size:120px;line-height:.85">{t['pts']}</span>
 <span style="font-size:44px;font-weight:900;margin-left:6px">分</span></div>
 <div><div style="font-size:60px;font-weight:900;color:#111">{t['name']}</div><div style="font-size:26px;color:#777">{ss[0]} · 背號 {t['number']}</div></div></div>"""
    c1, c2 = leader_colors(r, i)
    bg = c1 if c1 == c2 else f"linear-gradient(115deg,{c1} 0 50%,{c2} 50% 100%)"
    return f"""<div class="slide" style="background:{bg}">
<div class="bg" style="background:linear-gradient(160deg,rgba(255,255,255,.12) 0 38%,transparent 38% 100%)"></div>
<div class="streaks" style="opacity:.08"></div>
<div style="position:absolute;left:64px;top:56px;background:#0a0a0d;font-family:Chakra;font-size:28px;letter-spacing:4px;padding:8px 20px">{p['label']}</div>
<div style="position:absolute;left:64px;right:64px;top:150px;bottom:110px;display:flex;flex-direction:column">
 <div>
  <div style="font-size:{fit(head, 96)}px;font-weight:900;line-height:1.15;white-space:nowrap">{head}</div>
  <div style="font-size:{fit(sub, 36)}px;white-space:nowrap;margin-top:14px;font-weight:700;opacity:.9">{sub}</div></div>
 <div style="flex:1;display:flex;flex-direction:column;justify-content:center;text-align:center">
  <div style="font-size:34px;font-weight:700;opacity:.85;margin-bottom:6px">{narrative.zh_period(p['label'])}比分</div>
  <div class="anton" style="font-size:290px;line-height:.9;letter-spacing:-4px">{p['away_pts']}<span style="opacity:.4">:</span>{p['home_pts']}</div>
  <div style="font-size:34px;font-weight:700;display:flex;justify-content:center;gap:160px;margin-top:4px"><span>{a[0]}</span><span>{h[0]}</span></div></div>
 <div style="background:#fff;color:#111;border-radius:20px;padding:30px 36px">
  {total_row}
  {card}</div>
</div>
<div class="brand" style="position:absolute;bottom:48px;right:64px;font-size:22px;opacity:.7">@pro_sport.taiwan</div></div>"""


THEMES = {"paper": (paper_cover, paper_quarter), "poster": (poster_cover, poster_quarter)}
