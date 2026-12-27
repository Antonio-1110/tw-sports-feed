"""National-team posts, event radar and the external-timer tick."""
import datetime as dt
import pathlib
import re
import sys

import pytest
from bs4 import BeautifulSoup

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "render"), str(ROOT / "tpbl")]
import event_designs as E  # noqa: E402
import radar  # noqa: E402
import tick  # noqa: E402

FX = pathlib.Path(__file__).parent / "fixtures"
MATCH = """/result 中華隊 5:3 日本
賽事: 2027 世界12強賽
階段: 預賽A組
項目: 棒球
日期: 2027-11-08
焦點: 林昱珉 6局無失分
戰績: 日本 2-0; 中華隊 1-1; 韓國 1-1; 澳洲 0-2
下一戰: 11/10 18:30 韓國 @台北大巨蛋"""
MEDAL = """/medal 銀 林俊易 男子單打
賽事: 2026 世界羽聯年終賽
項目: 羽球
日期: 2026-12-20
比分: 21-18 15-21 19-21"""


# ---------------------------------------------------------------- parsing
def test_parse_match():
    s = E.parse(MATCH)
    assert s["kind"] == "match" and s["tw"] == {"name": "中華隊", "score": 5} and s["opp"] == {"name": "日本", "score": 3}
    assert s["standings"][1] == ["中華隊", 1, 1]
    assert s["next"] == {"when": "11/10 18:30", "opp": "韓國", "venue": "台北大巨蛋"}


def test_taiwan_written_second_is_swapped():
    s = E.parse("/result 南韓 78:71 中華台北\n賽事: 亞洲盃資格賽\n日期: 2027-02-26")
    assert s["tw"] == {"name": "中華台北", "score": 71} and s["opp"] == {"name": "南韓", "score": 78}
    assert E.headline(s) == "中華台北71比78不敵南韓"


def test_full_width_colon_and_比():
    s = E.parse("/result 中華隊 3比0 泰國\n賽事：亞錦賽\n日期：2027-05-01")
    assert s["tw"]["score"] == 3 and s["event"] == "亞錦賽"


@pytest.mark.parametrize("text,msg", [
    ("/result 中華隊 日本", "第一行"),
    ("/result 中華隊 5:3 日本\n日期: 2027-11-08", "賽事"),
    ("/result 中華隊 5:3 日本\n賽事: X\n日期: 11/8", "日期格式"),
    ("/result 中華隊 5:3 日本\n賽事: X\n日期: 2027-11-08\n戰績: 日本兩勝", "戰績格式"),
])
def test_parse_errors_explain_in_chinese(text, msg):
    with pytest.raises(E.SpecError, match=msg):
        E.parse(text)


def test_medal_headline_and_caption():
    s = E.parse(MEDAL)
    assert E.headline(s) == "林俊易男子單打奪銀"
    cap = E.caption(s)
    assert "比分 21-18 15-21 19-21" in cap and "#中華隊" in cap and "#羽球" in cap


def test_win_loss_draw_headlines():
    base = "\n賽事: X\n日期: 2027-01-01"
    assert "擊敗" in E.headline(E.parse("/result 中華隊 2:1 日本" + base))
    assert "不敵" in E.headline(E.parse("/result 中華隊 1:2 日本" + base))
    assert "戰平" in E.headline(E.parse("/result 中華隊 1:1 日本" + base))


# ---------------------------------------------------------------- slides
@pytest.mark.parametrize("text", [MATCH, MEDAL])
def test_slides_readable_and_branded(text):
    spec = E.parse(text)
    for html in E.slides(spec):
        sizes = [int(x) for x in re.findall(r"font-size:(\d+)px", html)]
        assert min(sizes) >= 30
        assert "國際賽" in html and f"height:{E.D.BAR}px" in html


def test_match_has_standings_and_next_slides():
    assert len(E.slides(E.parse(MATCH))) == 3
    assert len(E.slides(E.parse(MEDAL))) == 1


def test_taiwan_elements_never_in_opponent_grey():
    for html in E.slides(E.parse(MATCH)):
        for el in BeautifulSoup(html, "html.parser").select('[data-team="tw"]'):
            assert E.OPP.lower() not in el.get("style", "").lower()


def test_taiwan_row_highlighted_in_standings():
    html = E.standings_slide(E.parse(MATCH))
    row = BeautifulSoup(html, "html.parser").select_one('[data-team="tw"]')
    assert "中華隊" in row.get_text() and E.NAVY in row["style"]


# ---------------------------------------------------------------- radar
def test_bwf_calendar_parse():
    evs = radar.parse_bwf((FX / "bwf_cal_2027.html").read_text(encoding="utf-8"), 2027)
    taipei = [e for e in evs if e["name"] == "Taipei Open 2027"]
    assert taipei and taipei[0]["start"] == "2027-05-04" and taipei[0]["end"] == "2027-05-09" and taipei[0]["where"] == "TPE"
    assert any("Super 1000" in e["category"] for e in evs)


def test_news_filter_keeps_taiwan_results_only():
    items = radar.parse_news((FX / "gnews.xml").read_text(encoding="utf-8"))
    assert items and all(i["title"] for i in items)
    assert not radar.NEWS_SKIP.search("中華隊奪金") and radar.NEWS_SKIP.search("TPBL 國王勝")


def test_ticked_boxes_become_approved():
    evs = [{"id": "bwf-1", "name": "A", "sport": "羽球", "start": "2027-01-01", "end": "2027-01-02"},
           {"id": "wl-2", "name": "B", "sport": "棒球", "start": "2027-01-03", "end": "2027-01-03"}]
    body = radar.issue_body(evs, [], dt.date(2026, 12, 28))
    assert radar.approved_in(body) == []
    body = body.replace("- [ ] 🏸", "- [x] 🏸")
    assert [e["id"] for e in radar.approved_in(body)] == ["bwf-1"]


def test_watchlist_window():
    today = dt.date(2027, 10, 25)
    assert [e["id"] for e in radar.watchlist(today)] == ["wbsc-premier12-2027-taipei"]
    assert radar.watchlist(dt.date(2027, 1, 1)) == []


# ---------------------------------------------------------------- tick
@pytest.mark.parametrize("when,job,catchup", [
    ("2026-12-14 09:15", "site", False),        # Monday
    ("2026-12-16 09:15", "site", False),        # every day now, not only Mon/Thu
    ("2026-12-14 10:05", "radar", False),
    ("2026-12-13 08:45", "results", True),
    ("2026-12-13 21:03", "remind", False),
    ("2026-12-13 20:00", "results", False),
])
def test_tick(when, job, catchup):
    now = dt.datetime.fromisoformat(when).replace(tzinfo=tick.TZ)
    assert tick.decide(now) == (job, catchup)


def test_same_story_from_two_outlets_counts_once():
    a = "世界中學生運動會落幕中華隊摘12金14銀32銅"
    b = "2026年世界中學生運動會中華隊奪12金14銀32銅成績亮眼"
    assert radar._similar(a, b)
    assert not radar._similar(a, "陳彥彬勇奪THE WORLD澳門站冠軍")
