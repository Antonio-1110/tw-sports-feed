import datetime as dt
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "render"))

import story_timing as st  # noqa: E402


def game(gid, date, time, away, home):
    return {"game_id": gid, "date": date, "time": time, "away": {"key": away}, "home": {"key": home}}


T = dt.datetime.fromisoformat


def test_window_opens_23h_before_and_closes_1h_before():
    g = game(1, "2026-12-20", "17:00", "mars", "dea")
    assert st.LEAD == dt.timedelta(hours=23)
    assert st.plan([g], T("2026-12-19T17:59"), set())[0] == []
    assert [x[0]["game_id"] for x in st.plan([g], T("2026-12-19T18:00"), set())[0]] == [1]
    assert [x[0]["game_id"] for x in st.plan([g], T("2026-12-20T16:00"), set())[0]] == [1]   # late timer still posts
    assert st.plan([g], T("2026-12-20T16:01"), set())[0] == []


def test_published_story_is_not_posted_again():
    g = game(1, "2026-12-20", "17:00", "mars", "dea")
    assert st.plan([g], T("2026-12-19T20:00"), {"1"}) == ([], [])


def test_held_while_a_team_is_mid_game_then_posted_after_wait():
    earlier = game(1, "2026-12-19", "17:00", "mars", "kings")      # still in progress (not completed)
    g = game(2, "2026-12-20", "17:00", "dea", "mars")
    due, held = st.plan([earlier, g], T("2026-12-19T18:30"), set())
    assert due == [] and [h[0]["game_id"] for h in held] == [2]
    due, held = st.plan([earlier, g], T("2026-12-19T21:01"), set())  # 4 h after that tip-off: post anyway
    assert [d[0]["game_id"] for d in due] == [2] and held == []


def test_other_teams_games_do_not_hold():
    other = game(1, "2026-12-19", "17:00", "kings", "leopards")
    g = game(2, "2026-12-20", "17:00", "dea", "mars")
    assert [d[0]["game_id"] for d in st.plan([other, g], T("2026-12-19T19:30"), set())[0]] == [2]


def test_gate_cache_check_story_leagues_and_unpublished():
    cache = [{"key": "other-x", "league": "other", "start": "2026-12-20T17:00"},
             {"key": "77", "league": "tpbl", "start": "2026-12-20T17:00"},
             {"key": "plg-9", "league": "plg", "start": "2026-12-20T17:00"}]
    assert st.any_due_from_cache(cache, T("2026-12-19T20:00"), set())["key"] == "77"
    assert st.any_due_from_cache(cache, T("2026-12-19T20:00"), {"77"})["key"] == "plg-9"
    assert st.any_due_from_cache(cache, T("2026-12-19T20:00"), {"77", "plg-9"}) is None
    assert st.any_due_from_cache(cache, T("2026-12-19T10:00"), set()) is None


def test_story_has_no_sticker_space_or_sticker_text():
    import json
    import preview
    items = json.loads((ROOT / "fixtures" / "upcoming_week.json").read_text(encoding="utf-8"))
    g = items[0]
    h = preview.story_html(g, items, preview.start_of(g) - st.LEAD, asof=preview.start_of(g) - st.LEAD)
    assert "貼圖" not in h and "dashed" not in h
    assert "@pro_sport.taiwan" in h
    sizes = [int(x) for x in re.findall(r"font-size:(\d+)px", h)]
    assert min(sizes) >= 24


def _plg_sched():
    def g(i, date, time, away, home, a=0, h=0):
        return {"id": i, "date": date, "time": time, "venue": "桃園", "away": away, "home": home,
                "away_score": a, "home_score": h, "status": "COMPLETED" if (a or h) else "SCHEDULED"}
    return [g(1, "2026-11-01", "17:00", "勇士", "領航猿", 90, 80),
            g(2, "2026-11-08", "17:00", "領航猿", "勇士", 101, 99),
            g(3, "2026-11-15", "17:00", "方舟", "勇士", 70, 88),
            g(4, "2026-11-20", "19:00", "獵鷹", "勇士", 50, 40),     # live score: started 1 h before `now` below
            g(5, "2026-11-21", "17:00", "領航猿", "勇士")]


def test_plg_preview_items_shape_and_form():
    sys.path.insert(0, str(ROOT / "sources"))
    import plg_adapter
    now = T("2026-11-20T20:00")
    items = plg_adapter.preview_items(_plg_sched(), now, 2)
    ids = [x["game_id"] for x in items]
    assert ids == ["plg-4", "plg-5"]                       # the live game is not counted as final
    g = items[1]
    assert g["league"] == "plg" and g["weekday"] == "(六)"
    assert g["home"]["key"] == "braves" and g["away"]["key"] == "pilots"
    assert g["form"]["home"] == {"wins": 2, "losses": 1, "streak_type": "W", "streak": 1, "last5": "WLW"}
    assert [m["winner"] for m in g["h2h"]] == ["braves", "pilots"]
    # 勇士 are mid-game (plg-4), so their next story waits
    due, held = st.plan(items, T("2026-11-20T20:00"), set())
    assert due == [] and [h[0]["game_id"] for h in held] == ["plg-5"]


def test_plg_story_label_and_file_name():
    sys.path.insert(0, str(ROOT / "sources"))
    import plg_adapter
    import preview
    import calendar_links as cal
    items = plg_adapter.preview_items(_plg_sched(), T("2026-11-20T23:30"), 2)
    g = items[-1]
    h = preview.story_html(g, items, T("2026-11-20T23:30"), asof=T("2026-11-20T23:30"))
    assert "PLG 例行賽" in h and "TPBL" not in h
    assert cal.ics_name(g) == "plg-20261121-pilots-vs-braves.ics"
    cache = [{"key": "plg-5", "league": "plg", "start": "2026-11-21T17:00"}]
    assert st.any_due_from_cache(cache, T("2026-11-20T20:00"), set())["key"] == "plg-5"
