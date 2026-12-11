"""
Event radar: a weekly shortlist of non-league events worth posting, approved by hand.

Sources
  * radar/watchlist.json             hand-kept national-team / big events (dates confirmed by a source)
  * BWF calendar (bwfbadminton.com)  World Tour Super 500+ / Finals / World Championships
  * Google News RSS                  last 7 days of 中華隊 / 中華台北 / 台灣選手 results, as reading material

Flow
  python radar.py weekly   -> opens a GitHub issue 「賽事雷達 YYYY-MM-DD」 with a checkbox per upcoming event
                              (next 21 days) and a list of recent news results.
  python radar.py sync     -> reads the boxes the owner ticked in radar issues -> state/events_approved.json
  python radar.py remind   -> on each day of an approved event, comments once in its radar issue asking for the
                              result in /result or /medal form (handled by events.py -> preview -> /post).
Nothing here posts to Instagram: the owner approves events, writes the result line and confirms with /post.

Standard library only. Needs GITHUB_TOKEN (issues: write) and GITHUB_REPOSITORY in the environment.
"""
from __future__ import annotations

import datetime as dt
import email.utils
import html
import json
import os
import pathlib
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent
STATE = ROOT / "state"
TZ = dt.timezone(dt.timedelta(hours=8))
AHEAD = dt.timedelta(days=21)
UA = {"User-Agent": "Mozilla/5.0 (pro_sport.taiwan radar)"}
LABEL = "radar"

BWF_CAL = "https://corporate.bwfbadminton.com/events/calendar/{year}/all/0/-1/"
BWF_KEEP = re.compile(r"Super (1000|750|500)|World Tour Finals|World Championships|Sudirman|Thomas|Uber|Asia Championships", re.I)
NEWS = "https://news.google.com/rss/search?q={q}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
NEWS_QUERIES = ["中華隊 when:7d", "中華台北 奪牌 when:7d", "台灣選手 冠軍 when:7d"]
NEWS_WANT = re.compile(r"中華隊|中華台北|台灣|臺灣|台將|國手")
NEWS_RESULT = re.compile(r"勝|敗|奪|冠|金|銀|銅|晉級|擊敗|不敵|逆轉|決賽|四強|八強|晉")
NEWS_SKIP = re.compile(r"TPBL|PLG|P\. ?LEAGUE|TPVL|企排|企業聯賽|中職|CPBL|彩券|運彩|十大|討論牆|幾點打|直播|贊助|法院|旅遊")
MONTHS = {m: i for i, m in enumerate("JANUARY FEBRUARY MARCH APRIL MAY JUNE JULY AUGUST SEPTEMBER OCTOBER NOVEMBER DECEMBER".split(), 1)}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "ignore")


# ---------------------------------------------------------------- sources
def watchlist(today):
    data = json.loads((ROOT / "radar" / "watchlist.json").read_text(encoding="utf-8"))
    out = []
    for e in data["events"]:
        start, end = dt.date.fromisoformat(e["start"]), dt.date.fromisoformat(e.get("end", e["start"]))
        if end >= today and start <= today + AHEAD:
            out.append({**e, "start": start.isoformat(), "end": end.isoformat()})
    return out


def parse_bwf(page, year):
    """Tournaments from a BWF calendar page: [{id, name, start, end, country, category}]."""
    out, month = [], None
    for m in re.finditer(r'<h2 class="bwf-title_under--red[^"]*">\s*([A-Z]+)\s*</h2>|<tr class="bg-light[^"]*">(.*?)</tr>', page, re.S):
        if m.group(1):
            month = MONTHS.get(m.group(1).strip())
            continue
        row = m.group(2)
        name = re.search(r'data-target="#(\d+)">([^<]+)</a>', row)
        dates = re.search(r'class="mobile" width="10%">\s*(\d{1,2})\s*-\s*(\d{1,2})', row)
        cat = re.search(r'<div class="category">\s*<div class="name">([^<]+)', row)
        cc = re.search(r'class="country_code">\s*([A-Z]{3})', row)
        if not (name and dates and month):
            continue
        d1, d2 = int(dates.group(1)), int(dates.group(2))
        try:
            start = dt.date(year, month, d1)
            end = dt.date(year, month if d2 >= d1 else month % 12 + 1, d2)
        except ValueError:
            continue
        out.append({"id": f"bwf-{name.group(1)}", "name": html.unescape(name.group(2)).strip(), "sport": "羽球",
                    "start": start.isoformat(), "end": end.isoformat(), "where": cc.group(1) if cc else "",
                    "category": html.unescape(cat.group(1)).strip() if cat else ""})
    return out


def bwf(today):
    found = []
    for year in sorted({today.year, (today + AHEAD).year}):
        try:
            found += parse_bwf(get(BWF_CAL.format(year=year)), year)
        except Exception as e:   # noqa: BLE001 - one source failing must not stop the radar
            print("bwf", year, "failed:", e)
    keep = []
    for e in found:
        s, en = dt.date.fromisoformat(e["start"]), dt.date.fromisoformat(e["end"])
        if en >= today and s <= today + AHEAD and (BWF_KEEP.search(e["category"]) or e["where"] == "TPE"):
            keep.append(e)
    return keep


def parse_news(xml_text):
    items = []
    for it in ET.fromstring(xml_text).iter("item"):
        title = (it.findtext("title") or "").strip()
        src = it.find("source")
        items.append({"title": title, "link": it.findtext("link") or "", "source": src.text if src is not None else "",
                      "date": it.findtext("pubDate") or ""})
    return items


def _similar(a, b):
    """Same story from two outlets: most character pairs in common."""
    A = {a[i:i + 2] for i in range(len(a) - 1)}
    B = {b[i:i + 2] for i in range(len(b) - 1)}
    return bool(A and B) and len(A & B) / min(len(A), len(B)) > 0.45


def news():
    seen, out = set(), []
    for q in NEWS_QUERIES:
        try:
            items = parse_news(get(NEWS.format(q=urllib.parse.quote(q))))
        except Exception as e:   # noqa: BLE001
            print("news failed:", e)
            continue
        for it in items:
            t = re.sub(r"\s+-\s+[^-]+$", "", it["title"])          # drop " - 來源" suffix
            key = re.sub(r"\W", "", t)[:18]
            if key in seen or not NEWS_WANT.search(t) or not NEWS_RESULT.search(t) or NEWS_SKIP.search(t):
                continue
            if any(_similar(re.sub(r"\W", "", t), re.sub(r"\W", "", o["title"])) for o in out):
                continue
            seen.add(key)
            out.append({**it, "title": t})
    def when(it):
        try:
            return email.utils.parsedate_to_datetime(it["date"])
        except Exception:   # noqa: BLE001
            return dt.datetime.min.replace(tzinfo=dt.timezone.utc)
    return sorted(out, key=when, reverse=True)[:15]


# ---------------------------------------------------------------- GitHub issues
def gh(method, path, body=None):
    url = f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}{path}"
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                                          "Accept": "application/vnd.github+json", **UA})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read() or b"null")


ICON = {"羽球": "🏸", "棒球": "⚾", "籃球": "🏀", "排球": "🏐", "桌球": "🏓", "網球": "🎾", "足球": "⚽", "田徑": "🏃"}


def fmt_range(e):
    s, en = dt.date.fromisoformat(e["start"]), dt.date.fromisoformat(e["end"])
    return f"{s.month}/{s.day}" + (f"–{en.month}/{en.day}" if en != s else "")


def issue_body(events, items, today):
    lines = [f"每週賽事雷達（{today.isoformat()}）。**勾選**想追蹤的賽事；比賽日會在這裡提醒你。",
             "比賽結束後在本 issue 留言結果，例如：", "```", "/result 中華隊 5:3 日本", "賽事: 2027 世界12強賽",
             "階段: 預賽A組", "項目: 棒球", "日期: 2027-11-08", "```",
             "會先回覆預覽圖，確認後回覆 `/post` 才會發到 Instagram。", "", "## 未來三週"]
    if not events:
        lines.append("（沒有符合條件的賽事）")
    for e in sorted(events, key=lambda e: e["start"]):
        extra = " ".join(x for x in (e.get("category", ""), e.get("where", "")) if x)
        lines.append(f"- [ ] {ICON.get(e['sport'], '🏅')} {e['name']}　{fmt_range(e)}　{extra} <!--id:{e['id']}-->")
    lines += ["", "## 最近 7 天新聞中的台灣成績（參考用，要發的話留言 /result 或 /medal）"]
    if not items:
        lines.append("（沒有找到）")
    for it in items:
        lines.append(f"- [{it['title']}]({it['link']})　{it['source']}")
    lines += ["", f"<!--radar-events:{json.dumps(events, ensure_ascii=False)}-->"]
    return "\n".join(lines)


def weekly():
    today = dt.datetime.now(TZ).date()
    events = {e["id"]: e for e in watchlist(today) + bwf(today)}
    body = issue_body(list(events.values()), news(), today)
    try:
        gh("POST", "/labels", {"name": LABEL, "color": "0b2e6b", "description": "Weekly event radar"})
    except Exception:   # noqa: BLE001 - label already exists
        pass
    issue = gh("POST", "/issues", {"title": f"賽事雷達 {today.isoformat()}", "body": body, "labels": [LABEL]})
    print("opened", issue["html_url"], len(events), "events")
    for old in gh("GET", f"/issues?labels={LABEL}&state=open&per_page=50"):
        if old["number"] != issue["number"] and not approved_in(old["body"] or ""):
            gh("PATCH", f"/issues/{old['number']}", {"state": "closed"})      # nothing ticked: tidy up


def approved_in(body):
    """Events whose box is ticked in a radar issue body."""
    meta = re.search(r"<!--radar-events:(.*?)-->", body, re.S)
    events = {e["id"]: e for e in json.loads(meta.group(1))} if meta else {}
    ticked = re.findall(r"^- \[[xX]\] .*?<!--id:([^>]+)-->", body, re.M)
    return [events[i] for i in ticked if i in events]


def sync():
    path = STATE / "events_approved.json"
    approved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for iss in gh("GET", f"/issues?labels={LABEL}&state=all&per_page=30"):
        for e in approved_in(iss["body"] or ""):
            approved.setdefault(e["id"], {**e, "issue": iss["number"], "reminded": []})
    path.write_text(json.dumps(approved, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(approved), "approved events")
    return approved


def remind():
    approved = sync()
    today = dt.datetime.now(TZ).date()
    for e in approved.values():
        s, en = dt.date.fromisoformat(e["start"]), dt.date.fromisoformat(e["end"])
        if s <= today <= en and today.isoformat() not in e["reminded"]:
            gh("POST", f"/issues/{e['issue']}/comments", {"body":
               f"📣 今天 {today.month}/{today.day}：{e['name']}。中華隊或台灣選手有成績的話，在這裡留言 `/result …` 或 `/medal …`（日期: {today.isoformat()}）。"})
            e["reminded"].append(today.isoformat())
    (STATE / "events_approved.json").write_text(json.dumps(approved, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    {"weekly": weekly, "sync": sync, "remind": remind}[sys.argv[1] if len(sys.argv) > 1 else "weekly"]()
