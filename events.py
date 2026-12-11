"""
Owner-only issue-comment commands for national-team / international posts.

  /result 中華隊 5:3 日本   (+ 賽事: / 日期: / 階段: / 項目: / 焦點: / 戰績: / 下一戰: lines)
  /medal 金 戴資穎 女子單打 (+ 賽事: / 日期: / 比分: …)
      -> renders the carousel into outputs/events/<slug>/, commits it, replies with preview links
  /post
      -> publishes the latest preview from this issue to Instagram (needs IG_PUBLISH on)

Runs from .github/workflows/events.yml on issue_comment. Only comments by the repository owner
(author_association OWNER) are acted on; anything else is ignored, because the repository is public.

  python events.py render   reads $GITHUB_EVENT_PATH, renders a /result or /medal comment
  python events.py post     reads $GITHUB_EVENT_PATH, publishes the issue's latest draft
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "render"), str(ROOT / "tpbl")]
OUT = ROOT / "outputs" / "events"
DRAFTS = ROOT / "state" / "event_drafts.json"


def payload():
    return json.loads(pathlib.Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))


def reply(issue, text):
    import radar
    radar.gh("POST", f"/issues/{issue}/comments", {"body": text})


def drafts():
    return json.loads(DRAFTS.read_text(encoding="utf-8")) if DRAFTS.exists() else {}


def render_cmd():
    ev = payload()
    if ev["comment"]["author_association"] != "OWNER":
        return
    issue, body = ev["issue"]["number"], ev["comment"]["body"]
    import event_designs as E
    try:
        spec = E.parse(body)
    except E.SpecError as e:
        reply(issue, f"⚠️ 看不懂這則留言：{e}")
        return
    folder = OUT / E.slug(spec)
    for old in folder.glob("*.jpg") if folder.exists() else []:
        old.unlink()                     # a corrected result replaces the previous preview
    os.chdir(ROOT / "render")
    paths = E.render_event(spec, str(folder))
    os.chdir(ROOT)
    (folder / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    (folder / "caption.txt").write_text(E.caption(spec), encoding="utf-8")
    d = drafts()
    d[str(issue)] = folder.name
    DRAFTS.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    subprocess.run(["git", "add", "-A", "outputs/events", "state/event_drafts.json"], check=True)
    subprocess.run(["git", "commit", "-q", "-m", f"event preview: {folder.name}"], check=True)
    subprocess.run(["git", "pull", "-q", "--rebase"], check=True)
    subprocess.run(["git", "push", "-q"], check=True)
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    repo = os.environ["GITHUB_REPOSITORY"]
    imgs = "\n".join(f"![{i}](https://raw.githubusercontent.com/{repo}/{sha}/{pathlib.Path(p).relative_to(ROOT).as_posix()})"
                     for i, p in enumerate(paths, 1))
    reply(issue, f"預覽（{len(paths)} 張）：\n\n{imgs}\n\n**貼文文字：**\n```\n{E.caption(spec)}\n```\n"
                 "沒問題的話回覆 `/post` 發到 Instagram；要修改就重新留言 `/result …` 或 `/medal …`。")


def post_cmd():
    ev = payload()
    if ev["comment"]["author_association"] != "OWNER":
        return
    issue = ev["issue"]["number"]
    name = drafts().get(str(issue))
    if not name:
        reply(issue, "⚠️ 這個 issue 還沒有預覽，先留言 `/result …` 或 `/medal …`。")
        return
    if os.environ.get("IG_PUBLISH", "on") != "on":
        reply(issue, "⏸ Instagram 發文目前暫停（IG_POST=off），沒有發出。")
        return
    import publish
    folder = OUT / name
    jpgs = publish.jpegs(folder)
    subprocess.run(["git", "add", "-A", "outputs/events"], check=True)
    subprocess.run(["git", "commit", "-q", "-m", f"event jpegs: {name}"], check=False)
    subprocess.run(["git", "pull", "-q", "--rebase"], check=True)
    subprocess.run(["git", "push", "-q"], check=True)
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    urls = [publish.raw_url(p, sha) for p in jpgs]
    media = publish.publish_carousel(urls, (folder / "caption.txt").read_text(encoding="utf-8"))
    reply(issue, f"✅ 已發到 Instagram（media id {media}）。")
    d = drafts()
    d.pop(str(issue), None)
    DRAFTS.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    subprocess.run(["git", "add", "state/event_drafts.json"], check=True)
    subprocess.run(["git", "commit", "-q", "-m", f"event posted: {name}"], check=False)
    subprocess.run(["git", "pull", "-q", "--rebase"], check=True)
    subprocess.run(["git", "push", "-q"], check=True)


if __name__ == "__main__":
    {"render": render_cmd, "post": post_cmd}[sys.argv[1]]()
