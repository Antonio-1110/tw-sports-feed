"""The history archive: volleyball storage and the copy to the HDD. No network."""
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "server"), str(ROOT / "sources")]
import archive  # noqa: E402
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
