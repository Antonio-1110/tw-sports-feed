"""History posts: the idea finder, the slide and the moving story. No network."""
import datetime as dt
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT)]
import history_finder as hf  # noqa: E402


def test_on_this_day_finds_the_record_and_skips_other_days():
    games = hf.load()
    ideas = hf.on_this_day(games, dt.date(2027, 1, 4))
    assert ideas[0]["facts"]["player"] == "古德溫" and ideas[0]["facts"]["value"] == 51
    assert ideas[0]["when"] == "去年今日"
    assert all(i["date"][5:] == "01-04" for i in ideas)
    assert hf.on_this_day(games, dt.date(2026, 1, 4)) == [] or all(i["date"] < "2026" for i in hf.on_this_day(games, dt.date(2026, 1, 4)))


def test_history_slide_passes_the_layout_check():
    from playwright.sync_api import sync_playwright
    sys.path[:0] = [str(ROOT / "render"), str(ROOT / "tools")]
    import designs
    import history_post
    import layout_audit
    import os
    idea = hf.on_this_day(hf.load(), dt.date(2027, 1, 4))[0]
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1080, "height": 1350})
        pg.set_content(f"<!DOCTYPE html><html><head><style>{designs.CSS}</style></head><body>{history_post.slide(idea)}</body></html>")
        probs = layout_audit.problems(pg.evaluate(layout_audit.JS), 1080, 1350)
        b.close()
    assert not probs


def test_unnamed_scorers_count_for_the_ranking_but_are_never_offered():
    def g(i, name, pts):
        return dict(league="tvl-men", id=str(i), date=f"2022-01-0{i}", season="2021-22", final=False, home="甲", away="乙", hs=3,
                    **{"as": 0}, venue="v", deficit=None, players=[dict(name=name, side="home", pts=pts)])
    games = [g(1, "", 39), g(2, "王", 30)]
    best = hf.bests(games)
    assert hf.records(games) == []
    assert all(i["kind"] != "performance" for i in hf.game_ideas(games[0], best))
    assert hf.game_ideas(games[1], best)[0]["facts"]["rank"] == 2


@pytest.mark.parametrize("day,pick", [((2027, 1, 4), 0), ((2026, 12, 25), 0)])      # a record night; a plain result
def test_history_story_stays_clear_of_the_story_buttons(day, pick):
    from playwright.sync_api import sync_playwright
    sys.path[:0] = [str(ROOT / "render"), str(ROOT / "tools")]
    import history_post
    import layout_audit
    import motion
    import os
    idea = hf.on_this_day(hf.load(), dt.date(*day))[pick]
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        pg.set_content(history_post._document(history_post.story(idea), (1080, 1920)))
        assert not layout_audit.problems(pg.evaluate(layout_audit.JS), 1080, 1920, story=True)
        still = pg.inner_text(".slide")
        pg.evaluate(motion.ANIM_JS % {"enter": motion.ENTER, "hold": 99, "out": 1, "pulse": motion.PULSE})
        pg.evaluate("__seek(0.8)")
        moving = pg.inner_text(".slide")
        pg.evaluate(f"__seek({motion.ENTER})")
        assert pg.inner_text(".slide") == still            # every number lands on its real value
        assert pick or day[0] != 2027 or moving != still   # and the hero number really counts
        b.close()
