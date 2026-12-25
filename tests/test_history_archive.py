"""The history archive: volleyball storage, the copy to the HDD, and the idea finder. No network."""
import datetime as dt
import pathlib
import sqlite3
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "server"), str(ROOT / "sources")]
import archive  # noqa: E402
import history_finder as hf  # noqa: E402
import volley_history as vh  # noqa: E402


def match(home_sets=3, away_sets=1, **kw):
    sets = [{"home": 25, "away": 20}] * home_sets + [{"home": 20, "away": 25}] * away_sets
    player = dict(side="home", team="甲", number=1, name="王", position=None, pts=20, attack=18, block=1, ace=1, extra=None)
    return {**dict(league="tpvl", game_id="g1", date="2025-10-04", time="18:30", home="甲", away="乙", home_sets=home_sets,
                   away_sets=away_sets, sets=sets, venue="v", attendance=1, phase="regular", final=True, players=[player]), **kw}


def test_only_finished_matches_are_valid():
    m = match()
    assert vh.valid(m["sets"], 3, 1)
    assert not vh.valid(m["sets"][:2], 2, 0)
    assert not vh.valid(m["sets"], 3, 2)


def test_season_runs_over_new_year():
    assert vh.season_of("2025-10-04") == vh.season_of("2026-03-01") == "2025-26"


def test_unchanged_match_is_not_rewritten(tmp_path):
    db = vh.connect(tmp_path / "v.sqlite")
    assert vh.store(db, match())
    before = (tmp_path / "v.sqlite").read_bytes()
    assert not vh.store(db, match())
    assert (tmp_path / "v.sqlite").read_bytes() == before
    assert vh.store(db, match(attendance=2))


def make(path, n):
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE games(id)")
    db.executemany("INSERT INTO games VALUES(?)", [(i,) for i in range(n)])
    db.commit()
    db.close()


def run(tmp_path, monkeypatch, new, old=None, damaged=False):
    data, dest = tmp_path / "data", tmp_path / "hdd"
    data.mkdir(), dest.mkdir()
    make(data / "a.sqlite", new)
    if damaged:
        (data / "a.sqlite").write_bytes(b"not a database, just some text" * 50)
    if old is not None:
        make(dest / "a.sqlite", old)
    monkeypatch.setattr(archive, "DATA", data)
    monkeypatch.setattr(archive, "DEST", dest)
    return archive.main(), dest


def test_copy_to_hdd(tmp_path, monkeypatch):
    rc, dest = run(tmp_path, monkeypatch, 5, 3)
    assert rc == 0 and archive.games(dest / "a.sqlite") == 5


def test_archive_never_shrinks(tmp_path, monkeypatch):
    rc, dest = run(tmp_path, monkeypatch, 2, 3)
    assert rc == 1 and archive.games(dest / "a.sqlite") == 3
    assert not list(dest.glob("*.tmp"))


def test_damaged_file_is_refused(tmp_path, monkeypatch):
    rc, dest = run(tmp_path, monkeypatch, 5, 3, damaged=True)
    assert rc == 1 and archive.games(dest / "a.sqlite") == 3


def test_no_hdd_no_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(archive, "DEST", tmp_path / "missing")
    assert archive.main() == 1 and not (tmp_path / "missing").exists()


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
