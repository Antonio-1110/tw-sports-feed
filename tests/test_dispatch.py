"""The home server's request to GitHub Actions (server/dispatch.py). No network."""
import io
import pathlib
import sys
import urllib.error

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "server"))
import dispatch  # noqa: E402


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(dispatch.time, "sleep", lambda s: None)


def refusal(code):
    return urllib.error.HTTPError("u", code, "m", {}, io.BytesIO(b"no"))


def test_inputs_exist_in_the_workflow():
    yml = (ROOT / ".github/workflows/pipeline.yml").read_text()
    for name in dispatch.payload("results")["inputs"]:
        assert f"\n      {name}:\n" in yml


def test_waits_for_its_own_run(monkeypatch):
    done = {"status": "completed", "html_url": "u"}
    lists = iter([
        [{"id": 5, **done, "conclusion": "failure"}],                                  # before the request
        [{"id": 5, **done, "conclusion": "failure"}],                                  # not listed yet
        [{"id": 6, "status": "in_progress"}, {"id": 5, **done, "conclusion": "failure"}],
        [{"id": 7, **done, "conclusion": "failure"}, {"id": 6, **done, "conclusion": "success"}],
    ])
    sent = []
    monkeypatch.setattr(dispatch, "runs", lambda: next(lists))
    monkeypatch.setattr(dispatch, "call", lambda m, p, b=None: sent.append(b))
    assert dispatch.main(["results", "--catchup", "--wait"]) == 0
    assert sent == [{"ref": "main", "inputs": {"job": "results", "catchup": "1", "loop": "0"}}]


@pytest.mark.parametrize("error,calls", [(refusal(403), 1), (OSError("offline"), dispatch.TRIES)])
def test_failure_is_reported(monkeypatch, error, calls):
    seen = []

    def fail():
        seen.append(1)
        raise error
    monkeypatch.setattr(dispatch, "runs", fail)
    assert dispatch.main(["results"]) == 1
    assert len(seen) == calls


@pytest.mark.parametrize("code,ok", [(422, 0), (403, 1), (401, 1)])
def test_check(monkeypatch, code, ok):
    def refuse(*a):
        raise refusal(code)
    monkeypatch.setattr(dispatch, "call", refuse)
    assert dispatch.main(["--check"]) == ok
