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


def test_window_opens_22h_before_and_closes_1h_before():
    g = game(1, "2026-12-20", "17:00", "mars", "dea")
    assert st.plan([g], T("2026-12-19T18:59"), set())[0] == []
    assert [x[0]["game_id"] for x in st.plan([g], T("2026-12-19T19:00"), set())[0]] == [1]
    assert [x[0]["game_id"] for x in st.plan([g], T("2026-12-20T16:00"), set())[0]] == [1]   # late timer still posts
    assert st.plan([g], T("2026-12-20T16:01"), set())[0] == []


def test_published_story_is_not_posted_again():
    g = game(1, "2026-12-20", "17:00", "mars", "dea")
    assert st.plan([g], T("2026-12-19T20:00"), {"1"}) == ([], [])


def test_held_while_a_team_is_mid_game_then_posted_after_wait():
    earlier = game(1, "2026-12-19", "17:00", "mars", "kings")      # still in progress (not completed)
    g = game(2, "2026-12-20", "17:00", "dea", "mars")
    due, held = st.plan([earlier, g], T("2026-12-19T19:30"), set())
    assert due == [] and [h[0]["game_id"] for h in held] == [2]
    due, held = st.plan([earlier, g], T("2026-12-19T21:01"), set())  # 4 h after that tip-off: post anyway
    assert [d[0]["game_id"] for d in due] == [2] and held == []


def test_other_teams_games_do_not_hold():
    other = game(1, "2026-12-19", "17:00", "kings", "leopards")
    g = game(2, "2026-12-20", "17:00", "dea", "mars")
    assert [d[0]["game_id"] for d in st.plan([other, g], T("2026-12-19T19:30"), set())[0]] == [2]


def test_gate_cache_check_only_tpbl_and_unpublished():
    cache = [{"key": "plg-9", "league": "plg", "start": "2026-12-20T17:00"},
             {"key": "77", "league": "tpbl", "start": "2026-12-20T17:00"}]
    assert st.any_due_from_cache(cache, T("2026-12-19T20:00"), set())["key"] == "77"
    assert st.any_due_from_cache(cache, T("2026-12-19T20:00"), {"77"}) is None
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
