"""Moving stories: the video is sent when there is one, and the still always remains the way out."""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "render"))

import motion  # noqa: E402
import publish  # noqa: E402


class Reply:
    def __init__(self, code=200, body=None):
        self.status_code, self.body, self.text = code, body or {"success": True}, "reply"

    def json(self):
        return self.body


@pytest.fixture
def insta(monkeypatch, tmp_path):
    """A pretend Instagram: records calls; `status` is what containers report, by container id."""
    log = {"calls": [], "uploads": [], "status": {}, "reply": Reply()}

    def call(method, path, **kw):
        log["calls"].append((method, path, kw))
        if method == "GET":
            return {"status_code": log["status"].get(path, "FINISHED")}
        if path.endswith("media_publish"):
            return {"id": "published"}
        return {"id": "vid" if kw.get("upload_type") else "img"}

    def post(url, data=None, headers=None, timeout=None):
        log["uploads"].append((url, data, headers))
        if isinstance(log["reply"], Exception):
            raise log["reply"]
        return log["reply"]
    monkeypatch.setenv("IG_TOKEN", "t")
    monkeypatch.setattr(publish, "call", call)
    monkeypatch.setattr(publish.requests, "post", post)
    monkeypatch.setattr(publish.time, "sleep", lambda s: None)
    log["jpg"] = tmp_path / "s.jpg"
    log["jpg"].write_bytes(b"j")
    return log


def test_video_is_uploaded_when_filmed(insta):
    insta["jpg"].with_suffix(".mp4").write_bytes(b"12345")
    assert publish.story_container(insta["jpg"], "http://x/s.jpg") == ("vid", "video")
    url, data, headers = insta["uploads"][0]
    assert url.endswith("/vid") and data == b"12345" and headers["file_size"] == "5"
    assert not any("image_url" in kw for _, _, kw in insta["calls"])


def test_still_is_posted_without_a_video(insta):
    assert publish.story_container(insta["jpg"], "http://x/s.jpg") == ("img", "still")
    assert insta["uploads"] == []


@pytest.mark.parametrize("reply,status", [
    (Reply(400), "FINISHED"), (Reply(200, {"success": False}), "FINISHED"), (Reply(), "ERROR"),
    (publish.requests.ConnectionError("down"), "FINISHED")])
def test_still_is_posted_if_the_video_is_refused(insta, reply, status):
    insta["jpg"].with_suffix(".mp4").write_bytes(b"1")
    insta["reply"], insta["status"]["vid"] = reply, status
    assert publish.story_container(insta["jpg"], "http://x/s.jpg") == ("img", "still")


def test_refused_video_still_publishes_exactly_one_story(insta, monkeypatch, tmp_path):
    monkeypatch.setattr(publish, "ROOT", tmp_path)
    monkeypatch.setattr(publish, "STATE", tmp_path)
    monkeypatch.setenv("IG_PUBLISH", "on")
    insta["jpg"].with_suffix(".mp4").write_bytes(b"1")
    insta["status"]["vid"] = "ERROR"
    (tmp_path / "stories_due.json").write_text(json.dumps([{"key": "1", "path": "s.jpg", "tipoff": "2999-01-01T19:00"}]))
    publish.stories()
    assert [kw for _, p, kw in insta["calls"] if p.endswith("media_publish")] == [{"creation_id": "img"}]
    assert json.loads((tmp_path / "published_stories.json").read_text()) == ["1"]
    assert json.loads((tmp_path / "stories_due.json").read_text()) == []


def test_animator_script_fills_in():
    js = motion.ANIM_JS % {"enter": 1, "hold": 2, "out": 1, "pulse": 1}
    assert "%%" not in js and "const ENTER = 1, HOLD = 2" in js
