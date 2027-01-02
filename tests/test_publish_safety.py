"""Never post twice, never drop a failed post. Graph API and git are faked: no network."""
import datetime as dt
import json
import pathlib
import subprocess
import time

import pytest
import requests

import gate
import publish

TODAY = dt.datetime.now(gate.TZ).date()
ROOT = pathlib.Path(__file__).resolve().parent.parent


class Graph:
    """Just enough of the Graph API: containers, media_publish, the account's posts, debug_token."""

    def __init__(self):
        self.posts, self.captions, self.fail, self.token = [], {}, [], {}

    def request(self, method, url, params=None, data=None, timeout=None):
        path, kw = url.split("/v23.0/")[1], params or data
        what = path.split("/")[-1]
        if self.fail and self.fail[0][0] == (method, what):
            _, mode = self.fail.pop(0)
            if mode == "refused":
                return _Reply({"error": {"message": "refused"}})
            if mode == "timeout_after_accept":
                self._accept(kw["creation_id"])
            raise requests.Timeout(f"{url}?access_token=SECRET")
        if (method, what) == ("GET", "media"):
            return _Reply({"data": list(reversed(self.posts))})
        if (method, what) == ("POST", "media"):
            cid = f"c{len(self.captions)}"
            self.captions[cid] = kw.get("caption")
            return _Reply({"id": cid})
        if what == "media_publish":
            return _Reply({"id": self._accept(kw["creation_id"])})
        if what == "debug_token":
            return _Reply({"data": self.token})
        return _Reply({"status_code": "FINISHED"})

    def _accept(self, cid):
        mid = f"m{len(self.posts)}"
        self.posts.append({"id": mid, "caption": self.captions[cid]})
        return mid


class _Reply:
    status_code = 200

    def __init__(self, j):
        self.j = j

    def json(self):
        return self.j


@pytest.fixture
def env(tmp_path, monkeypatch):
    state, out = tmp_path / "state", tmp_path / "outputs" / "results"
    state.mkdir()
    out.mkdir(parents=True)
    (state / "published_ig.json").write_text("[]")
    (state / "schedule_cache.json").write_text("[]")
    graph = Graph()
    monkeypatch.setattr(publish, "ROOT", tmp_path)
    monkeypatch.setattr(publish, "STATE", state)
    monkeypatch.setattr(publish, "OUT", out)
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(requests, "request", graph.request)
    monkeypatch.setenv("IG_TOKEN", "SECRET")
    monkeypatch.setenv("IG_PUBLISH", "on")
    monkeypatch.delenv("LOOKBACK_DAYS", raising=False)
    monkeypatch.delenv("LAST_PASS", raising=False)
    return graph, state, out


def game(out, name="tpbl-a-vs-b", days_ago=0, time_="19:00"):
    f = out / name
    f.mkdir()
    r = {"date": (TODAY - dt.timedelta(days=days_ago)).isoformat(), "time": time_, "away": {"name": "甲"},
         "home": {"name": "乙"}, "away_score": 90, "home_score": 100, "periods": [], "venue": "v"}
    (f / "data.json").write_text(json.dumps(r), encoding="utf-8")
    (f / "1.jpg").write_bytes(b"j")
    return f


def read(state, name):
    p = state / name
    return json.loads(p.read_text()) if p.exists() else None


def now():
    return dt.datetime.now(gate.TZ)


def test_a_publish_that_timed_out_after_instagram_accepted_it_is_not_repeated(env, capsys):
    graph, state, out = env
    game(out)
    graph.fail = [(("POST", "media_publish"), "timeout_after_accept")]
    with pytest.raises(SystemExit):
        publish.results()
    publish.results()
    assert len(graph.posts) == 1
    assert read(state, "published_ig.json") == ["tpbl-a-vs-b"]
    assert read(state, "ig_media_ids.json")["tpbl-a-vs-b"]["id"] == "m0"
    assert read(state, "publish_attempts.json") == {}
    assert "SECRET" not in capsys.readouterr().out


def test_the_same_score_on_another_date_is_a_different_game(env):
    graph, _, out = env
    game(out, "old", days_ago=1)
    game(out, "new")
    publish.results()
    assert len(graph.posts) == 2


def test_nothing_is_posted_when_the_account_cannot_be_read(env):
    graph, state, out = env
    game(out, "one")
    game(out, "two", days_ago=1)
    graph.fail = [(("GET", "media"), "timeout")]
    with pytest.raises(SystemExit, match="two, one"):
        publish.results()
    assert graph.posts == [] and read(state, "published_ig.json") == []


def test_a_refused_post_keeps_the_loop_going_and_posts_next_pass(env):
    graph, state, out = env
    game(out)
    graph.fail = [(("POST", "media_publish"), "refused")]
    with pytest.raises(SystemExit):
        publish.results()
    assert gate.unpublished(now()) == ["tpbl-a-vs-b"]
    publish.results()
    assert len(graph.posts) == 1 and gate.unpublished(now()) == []


def test_the_loop_gives_up_after_the_cap_and_ignores_held_folders(env, monkeypatch):
    _, state, out = env
    (game(out, "held") / "CHECK_FAILED.txt").write_text("colour")
    game(out, "broken")
    (state / "publish_attempts.json").write_text(json.dumps({"broken": gate.MAX_ATTEMPTS - 1}))
    assert gate.unpublished(now()) == ["broken"]
    (state / "publish_attempts.json").write_text(json.dumps({"broken": gate.MAX_ATTEMPTS}))
    assert gate.unpublished(now()) == []
    (state / "publish_attempts.json").write_text("{}")
    monkeypatch.setenv("IG_PUBLISH", "off")
    assert gate.unpublished(now()) == []


def test_the_last_pass_holds_nothing_back(env, monkeypatch):
    graph, _, out = env
    game(out)
    monkeypatch.setattr(publish, "waiting_for_earlier", lambda start: True)
    publish.results()
    assert graph.posts == []
    monkeypatch.setenv("LAST_PASS", "1")
    publish.results()
    assert len(graph.posts) == 1


def test_a_normal_run_leaves_a_3_day_old_post_for_the_catch_up(env, monkeypatch):
    graph, state, out = env
    game(out, "late", days_ago=3)
    game(out, "stale", days_ago=5)
    publish.results()
    assert graph.posts == [] and read(state, "published_ig.json") == ["stale"]
    monkeypatch.setenv("LOOKBACK_DAYS", "4")
    publish.results()
    assert len(graph.posts) == 1


@pytest.mark.parametrize("days,red", [(60, False), (10, True), (-1, True)])
def test_token_access_running_out_turns_the_run_red(env, capsys, days, red):
    graph = env[0]
    graph.token = {"is_valid": True, "expires_at": 0, "data_access_expires_at": int(time.time()) + days * 86400}
    if red:
        with pytest.raises(SystemExit, match="RENEW IG_TOKEN"):
            publish.check_token()
    else:
        publish.check_token()
    assert "SECRET" not in capsys.readouterr().out


def run_job(tmp_path, push_failures, **env):
    """scripts/run_job.sh with fake git, python and sleep; returns (exit code, the calls it made)."""
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    log, left = tmp_path / "calls", tmp_path / "left"
    left.write_text(str(push_failures))
    tools = {
        "git": f'''echo "git $*" >> {log}
[ "$1 $2" = "diff --cached" ] && exit 1
if [ "$1" = push ]; then n=$(cat {left}); if [ $n -gt 0 ]; then echo $((n-1)) > {left}; exit 1; fi; fi
exit 0''',
        "python": f'echo "$* lookback=${{LOOKBACK_DAYS:-}} last=${{LAST_PASS:-}}" >> {log}',
        "python3": "exit 1",
        "sleep": "exit 0",
    }
    for name, body in tools.items():
        (bin_ / name).write_text(f"#!/bin/bash\n{body}\n")
        (bin_ / name).chmod(0o755)
    r = subprocess.run(["bash", str(ROOT / "scripts" / "run_job.sh")], cwd=tmp_path,
                       env={"PATH": f"{bin_}:/usr/bin:/bin", "JOB": "results", **env})
    return r.returncode, log.read_text()


def test_a_push_that_works_on_retry_is_fine(tmp_path):
    code, calls = run_job(tmp_path, 2, SINGLE="1")
    assert code == 0 and "publish.py results" in calls


def test_after_a_failed_push_nothing_more_is_published(tmp_path):
    code, calls = run_job(tmp_path, 99)
    assert code == 1
    assert "publish.py stories" not in calls and "publish.py results" not in calls
    assert calls.count("pipeline.py results") == 1


def test_the_catch_up_looks_back_4_days_and_checks_the_token(tmp_path):
    code, calls = run_job(tmp_path, 0, CATCHUP="1", LOOKBACK_DAYS="")
    assert code == 0
    assert "publish.py token" in calls
    assert "publish.py results lookback=4 last=1" in calls


def test_a_given_lookback_wins(tmp_path):
    _, calls = run_job(tmp_path, 0, CATCHUP="1", LOOKBACK_DAYS="10")
    assert "publish.py results lookback=10" in calls
