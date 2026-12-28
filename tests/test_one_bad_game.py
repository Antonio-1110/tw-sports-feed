"""One game with missing or odd data must not stop the other games from posting. No network."""
import datetime as dt
import json
import subprocess

import pytest
import requests

import pipeline
import publish

import plg  # noqa: E402  (pipeline puts sources/ on the path)
import render
import tpvl
import tpvl_adapter
import tvl

TODAY = dt.datetime.now(pipeline.tpbl.TZ).date().isoformat()
TEAMS = list(tpvl_adapter.TEAMS)


def sched(slug, hour, home, away, hs=3, as_=0):
    return {"slug": slug, "start_time": f"{TODAY}T{hour}:00", "home": TEAMS[home], "away": TEAMS[away],
            "home_sets": hs, "away_sets": as_, "status": "final", "venue": "v"}


def match(m):
    p = [{"name": "p", "jersey_number": 1, "position": "OH", "points": 9, "attack_points": 9, "block_points": 0,
          "serve_points": 0, "attack_total": 9, "attack_fault": 0}]
    return {"slug": m["slug"], "home": m["home"], "away": m["away"], "is_final": True, "players": {"home": p, "away": p},
            "sets": [{"set": i, "home": 25, "away": 20} for i in (1, 2, 3)]}


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Run one results pass over a TPVL schedule; returns (posted keys, results folders, exit message)."""
    def go(games, fake_render=lambda *a, **k: ["x"]):
        monkeypatch.setattr(pipeline, "STATE", tmp_path / "state")
        monkeypatch.setattr(pipeline, "OUT", tmp_path / "out")
        for name in ("run_history", "write_schedule_cache", "prune_outputs"):
            monkeypatch.setattr(pipeline, name, lambda: None)
        monkeypatch.setattr(pipeline.tpbl, "season_games", lambda: [])
        monkeypatch.setattr(plg, "schedule", lambda: [])
        monkeypatch.setattr(tvl, "schedule", lambda g: [])
        monkeypatch.setattr(tpvl, "schedule", lambda: games)
        monkeypatch.setattr(tpvl, "match", lambda slug: match(next(g for g in games if g["slug"] == slug)))
        monkeypatch.setattr(render, "render", fake_render)
        error = None
        try:
            pipeline.run_results(2)
        except SystemExit as e:
            error = str(e)
        return (json.loads((tmp_path / "state/posted_results.json").read_text()),
                sorted(p.name for p in (tmp_path / "out/results").glob("*")), error)
    return go


def test_final_without_a_set_score_waits_and_the_rest_post(run):
    """2026-12-27: TPVL marked a match final before giving its set score, and every later result was stuck."""
    posted, folders, error = run([sched("g1", 13, 0, 1, None, None), sched("g2", 17, 2, 3)])
    assert posted == ["tpvl-g2"] and len(folders) == 1
    assert error is None                          # waiting for the score is normal, not a failure
    data = json.loads(next((pipeline.OUT / "results").glob("*/data.json")).read_text())
    assert "standings" not in data                # a table missing a match would be wrong


def test_a_crash_is_contained_and_reported(run):
    def fake(path, out, **k):
        if json.loads(open(path).read())["game_id"] == "tpvl-g1":
            raise ValueError("odd data")
        return ["x"]
    posted, folders, error = run([sched("g1", 13, 0, 1), sched("g2", 17, 2, 3)], fake)
    assert posted == ["tpvl-g2"]
    assert len(folders) == 1                      # no half-made carousel left for publish.py
    assert "tpvl-g1" in error                     # the run ends red


def test_a_league_site_down_does_not_stop_the_others(run, monkeypatch):
    def down():
        raise requests.ConnectionError("down")
    monkeypatch.setattr(pipeline, "run_plg_results", lambda *a: down())
    posted, _, error = run([sched("g2", 17, 2, 3)])
    assert posted == ["tpvl-g2"] and "plg schedule" in error


def test_unscored_match_is_not_a_loss_in_the_record():
    games = [sched("g1", 13, 0, 1, None, None), sched("g2", 15, 0, 1)]
    assert tpvl_adapter.form(games, TEAMS[0], f"{TODAY}T23:00:00") == {"wins": 1, "losses": 0, "streak_type": "W", "streak": 1}


def test_a_failed_post_neither_stops_nor_reposts_the_others(tmp_path, monkeypatch, capsys):
    out, state = tmp_path / "results", tmp_path / "state"
    state.mkdir()
    for i, name in enumerate("abc"):
        (out / name).mkdir(parents=True)
        (out / name / "data.json").write_text(json.dumps({"date": dt.date.today().isoformat(), "time": f"1{i}:00"}))
        (out / name / "1.jpg").write_bytes(b"j")
    (state / "published_ig.json").write_text("[]")
    monkeypatch.setattr(publish, "OUT", out)
    monkeypatch.setattr(publish, "STATE", state)
    monkeypatch.setattr(publish, "raw_url", lambda p, sha: str(p))
    monkeypatch.setattr(publish, "caption", lambda r, plan: "c")
    monkeypatch.setenv("IG_PUBLISH", "on")

    def post(urls, text):
        if "/b/" in urls[0]:
            raise requests.ConnectionError("https://graph.facebook.com/?access_token=SECRET")
        if "/c/" in urls[0]:
            assert json.loads((state / "published_ig.json").read_text()) == ["a"]   # recorded at once
        return "id"
    monkeypatch.setattr(publish, "publish_carousel", post)
    with pytest.raises(SystemExit, match="b"):
        publish.results()
    assert json.loads((state / "published_ig.json").read_text()) == ["a", "c"]
    assert "SECRET" not in capsys.readouterr().out


@pytest.mark.parametrize("broken,code", [("results", 1), ("none", 0)])
def test_the_run_is_red_but_every_step_still_runs(tmp_path, broken, code):
    (tmp_path / "bin").mkdir()
    for tool, body in (("git", "exit 0"), ("python", f'echo "$*" >> {tmp_path}/calls; [ "$*" != "pipeline.py {broken}" ]')):
        p = tmp_path / "bin" / tool
        p.write_text(f"#!/bin/bash\n{body}\n")
        p.chmod(0o755)
    script = pipeline.ROOT / "scripts" / "run_job.sh"
    r = subprocess.run(["bash", str(script)], cwd=tmp_path, env={"PATH": f"{tmp_path}/bin:/usr/bin:/bin", "JOB": "results", "SINGLE": "1"})
    assert r.returncode == code
    assert "publish.py results" in (tmp_path / "calls").read_text()
