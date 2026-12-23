"""A post that failed the pre-publish visual check (CHECK_FAILED.txt) is never published."""
import json
import pathlib

import publish


def test_failed_check_is_held(tmp_path, monkeypatch, capsys):
    out, state = tmp_path / "results", tmp_path / "state"
    game = out / "tpbl-20261223-a-vs-b"
    game.mkdir(parents=True); state.mkdir()
    import datetime as dt
    (game / "data.json").write_text(json.dumps({"date": dt.date.today().isoformat(), "time": "19:00"}), encoding="utf-8")
    (game / "x_01.jpg").write_bytes(b"jpg")
    (game / "CHECK_FAILED.txt").write_text("cover: colour: 方舟 shows none of its team colours\n", encoding="utf-8")
    (state / "published_ig.json").write_text("[]")
    monkeypatch.setattr(publish, "OUT", out)
    monkeypatch.setattr(publish, "STATE", state)
    monkeypatch.setattr(publish, "waiting_for_earlier", lambda start: False)
    called = []
    monkeypatch.setattr(publish, "publish_carousel", lambda *a, **k: called.append(a) or "id")
    monkeypatch.setenv("IG_PUBLISH", "on")
    publish.results()
    assert not called
    assert "HELD (failed visual check)" in capsys.readouterr().out
    assert json.loads((state / "published_ig.json").read_text()) == []
