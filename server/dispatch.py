"""
Start one pipeline run on GitHub Actions (standard library only). server/tick.sh calls it: the home
server only keeps the time, GitHub does the work.

  python3 server/dispatch.py JOB [--catchup] [--loop] [--wait]
  python3 server/dispatch.py --check      -> can the token start runs? (starts nothing)

--catchup  results: morning pass for missed games
--loop     results: keep re-checking every 10 min while a game is in its window
--wait     return when the run has finished; exit 1 if it did not succeed
Needs GITHUB_TOKEN with Actions: Read and write.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request

REPO = "Antonio-1110/tw-sports-feed"
API = f"https://api.github.com/repos/{REPO}/actions/workflows/pipeline.yml"
TRIES, RETRY_S = 5, 30            # the laptop may have just booted and still be getting online
WAIT_S, POLL_S = 45 * 60, 20


def call(method, path, body=None):
    req = urllib.request.Request(
        API + path, method=method, data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                 "Accept": "application/vnd.github+json", "User-Agent": "tw-sports-feed"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
    return json.loads(raw) if raw else {}


def retrying(fn):
    """Retry network trouble and GitHub 5xx; a refusal (4xx) is final."""
    for i in range(1, TRIES + 1):
        try:
            return fn()
        except urllib.error.HTTPError as e:
            if e.code < 500 or i == TRIES:
                raise
        except OSError:
            if i == TRIES:
                raise
        time.sleep(RETRY_S)


def runs():
    return call("GET", "/runs?event=workflow_dispatch&per_page=20")["workflow_runs"]


def payload(job, catchup=False, loop=False):
    return {"ref": "main", "inputs": {"job": job, "catchup": str(int(catchup)), "loop": str(int(loop))}}


def wait_for(before):
    """Wait for the first run newer than id `before`; True if it succeeded."""
    end = time.monotonic() + WAIT_S
    while time.monotonic() < end:
        time.sleep(POLL_S)
        new = [r for r in retrying(runs) if r["id"] > before]
        if new:
            run = min(new, key=lambda r: r["id"])
            if run["status"] == "completed":
                print(f"{run['html_url']}: {run['conclusion']}")
                return run["conclusion"] == "success"
    print("still running after the wait limit; not waiting any longer")
    return False


def check():
    """A branch that doesn't exist: 422 means the token may start runs, 403 means it may not."""
    try:
        call("POST", "/dispatches", {"ref": "no-such-branch-permission-check", "inputs": {}})
    except urllib.error.HTTPError as e:
        return e.code == 422
    return False


def main(argv):
    if "--check" in argv:
        ok = check()
        print("GitHub Actions: OK" if ok else "The token cannot start runs: it needs Actions: Read and write.")
        return 0 if ok else 1
    job = argv[0]
    try:
        before = max((r["id"] for r in retrying(runs)), default=0)
        body = payload(job, "--catchup" in argv, "--loop" in argv)
        retrying(lambda: call("POST", "/dispatches", body))
        print(f"started on GitHub: {body['inputs']}")
        return 0 if "--wait" not in argv or wait_for(before) else 1
    except urllib.error.HTTPError as e:
        print(f"GitHub refused ({e.code}): {e.read().decode(errors='replace')[:300]}")
    except OSError as e:
        print(f"could not reach GitHub: {e}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
