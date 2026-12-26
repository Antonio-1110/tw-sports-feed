import datetime as dt
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import plan  # noqa: E402

T = dt.datetime.fromisoformat


def e(key, league, start):
    return {"key": key, "id": key, "league": league, "start": start}


def test_result_trigger_two_hours_after_tip_off():
    p = plan.triggers([e("tvl-men-1", "tvl", "2026-12-19T13:00")], T("2026-12-19T09:10"))
    assert p == [(T("2026-12-19T15:00"), "result tvl-men-1")]


def test_posted_game_and_past_or_far_games_are_skipped():
    cache = [e("1", "tvl", "2026-12-19T13:00"), e("2", "tvl", "2026-12-18T13:00"), e("3", "tvl", "2026-12-21T13:00")]
    assert plan.triggers(cache, T("2026-12-19T09:10"), posted={"1"}) == []


def test_story_first_at_23h_then_hourly_retries():
    p = plan.triggers([e("27573", "tpbl", "2026-12-20T17:00")], T("2026-12-19T09:10"))
    times = [t for t, why in p if why.startswith("story")]
    assert times[0] == T("2026-12-19T18:00")
    assert len(times) == plan.STORY_RETRIES + 1
    assert all(t <= T("2026-12-20T16:00") for t in times)


def test_no_story_for_published_or_tvl():
    cache = [e("27573", "tpbl", "2026-12-20T17:00"), e("tvl-men-1", "tvl", "2026-12-20T17:00")]
    p = plan.triggers(cache, T("2026-12-19T09:10"), published={"27573"})
    assert all(not why.startswith("story") for _, why in p)


def test_tpvl_gets_a_story_timer():
    p = plan.triggers([e("tpvl-2026-27-g33", "tpvl", "2026-12-26T13:30")], T("2026-12-25T09:10"))
    assert (T("2026-12-25T14:30"), "story tpvl-2026-27-g33") in p


def test_daily_run_after_the_23h_mark_still_gets_the_story_out():
    # laptop was off at 18:00 (tip-off 17:00 next day): the next run's plan still has the hourly retries
    p = plan.triggers([e("27573", "tpbl", "2026-12-20T17:00")], T("2026-12-19T20:30"))
    times = [t for t, why in p if why.startswith("story")]
    assert times[0] == T("2026-12-19T21:00") and times[-1] == T("2026-12-19T23:00")


def test_games_at_the_same_time_share_one_trigger():
    cache = [e("27573", "tpbl", "2026-12-19T17:00"), e("plg-736", "plg", "2026-12-19T17:00")]
    p = plan.triggers(cache, T("2026-12-19T09:10"), published={"27573", "plg-736"})
    assert p == [(T("2026-12-19T19:00"), "result 27573, result plg-736")]


def test_unit_lists_each_trigger():
    text = plan.unit_text([(T("2026-12-19T19:00"), "x")])
    assert "OnCalendar=2026-12-19 19:00:00 Asia/Taipei" in text
    assert "Persistent=true" in text
