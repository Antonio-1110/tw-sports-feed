"""
Publish result carousels to Instagram (Instagram API, Unified login, system-user token).

  python publish.py check      -> verify the token + account, show the publishing quota (no posting)
  python publish.py results    -> publish result folders not yet published (only when IG_PUBLISH=on;
                                  otherwise a dry run that prints the caption and image URLs)
  python publish.py token      -> exit 1 when the token's access is about to run out

Images are served from raw.githubusercontent.com at the pushed commit, so this runs AFTER the
outputs are committed and pushed. Instagram needs JPEG, so render step slides are converted here.
Env: IG_TOKEN (secret), IG_USER_ID, GITHUB_REPOSITORY, IG_PUBLISH ("on" to post).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import re
import subprocess
import sys
import time

import requests

ROOT = pathlib.Path(__file__).resolve().parent
STATE = ROOT / "state"
OUT = ROOT / "outputs" / "results"
API = "https://graph.facebook.com/v23.0"
UPLOAD = "https://rupload.facebook.com/ig-api-upload/v23.0"
MAX_AGE_DAYS = 2          # a normal run never posts a result older than this
CATCHUP_DAYS = 4          # the daily catch-up looks back this far (scripts/run_job.sh), so keep failed posts that long
TOKEN_WARN_DAYS = 14      # turn the run red when token access ends within this many days
HASHTAG_MAX = 5


def token():
    t = os.environ.get("IG_TOKEN", "").strip()
    if not t:
        sys.exit("IG_TOKEN secret is not set")
    return t


def ig_user():
    return os.environ.get("IG_USER_ID", "17841456820490649")


def call(method, path, **params):
    params["access_token"] = token()
    r = requests.request(method, f"{API}/{path}", params=params if method == "GET" else None,
                         data=params if method != "GET" else None, timeout=60)
    try:
        j = r.json()
    except ValueError:
        j = {"raw": r.text[:300]}
    if r.status_code >= 400 or "error" in j:
        err = j.get("error", j)
        raise RuntimeError(f"{method} {path}: {err.get('message', err) if isinstance(err, dict) else err}")
    return j


def _why(e):
    """Error text for the public log. Network errors quote the request URL, which holds the token: name only."""
    return type(e).__name__ if isinstance(e, requests.RequestException) else e


def whoami():
    """Which Facebook user/Page the token belongs to and what it can reach (names only, never the token)."""
    for path, kw in (("me", {"fields": "id,name"}), ("me/accounts", {"fields": "name,instagram_business_account{username}"}),
                     ("me/permissions", {})):
        try:
            print(path, "->", call("GET", path, **kw))
        except RuntimeError as e:
            print(path, "-> error:", str(e)[:160])


def check():
    whoami()
    me = call("GET", ig_user(), fields="username,name,media_count,followers_count")
    print("account:", {k: me.get(k) for k in ("username", "name", "media_count", "followers_count")})
    try:
        lim = call("GET", f"{ig_user()}/content_publishing_limit", fields="config,quota_usage")
        print("publishing limit:", lim.get("data"))
    except RuntimeError as e:
        print("limit check failed:", e)
    print("IG_PUBLISH =", os.environ.get("IG_PUBLISH", "(not set: dry run)"))
    try:   # what kind of token this is (never prints the token itself)
        tok = os.environ["IG_TOKEN"]
        d = call("GET", "debug_token", input_token=tok).get("data", {})
        print("token:", {k: d.get(k) for k in ("type", "app_id", "application", "expires_at", "data_access_expires_at", "profile_id", "user_id")})
        print("token scopes:", d.get("scopes"))
    except Exception as e:   # noqa: BLE001
        print("token debug failed:", e)
    # Meta answers a probe on a missing ID with the same "missing permissions" text either way,
    # so judge delete rights from the token itself: a Page token holding instagram_manage_contents.
    try:
        ok = d.get("type") == "PAGE" and "instagram_manage_contents" in (d.get("scopes") or [])
        print("delete permission:", "OK (Page token with instagram_manage_contents)" if ok else "MISSING")
    except NameError:
        print("delete permission: unknown (token debug failed)")


# ---------------------------------------------------------------- caption
def caption_volley(r, plan):
    L = lambda s: r[s]["name"]  # noqa: E731
    head, sub = plan.get("cover", ["", ""])
    lines = [head] + ([sub.replace("\u3000", "\n")] if sub else []) + [""]
    lines.append(f"{L('away')} {r['away_score']} : {r['home_score']} {L('home')}（終場）")
    lines.append("｜".join(f"第{i}局 {p['away_pts']}-{p['home_pts']}" for i, p in enumerate(r["periods"], 1)))
    for side in ("away", "home"):
        box = sorted(r.get("box", {}).get(side, []), key=lambda x: -x["points"])
        if box:
            b = box[0]
            lines.append(f"{L(side)}｜{b['name']} {b['points']}分（攻擊{b['attack']} 攔網{b['block']} 發球{b['ace']}）")
    lines.append(f"{r['date'].replace('-', '/')} {r.get('venue') or ''}".strip())
    lines += ["", "滑看數據對比 →",
              " ".join("#" + t for t in (r.get("hashtags") or ["TPVL", "台灣排球"]) + [L("away").replace(" ", ""), L("home").replace(" ", "")]),
              "（非官方帳號・數據來源：聯盟官網）"]
    return "\n".join(lines)[:2100]


def caption(r, plan):
    if r.get("sport") == "volleyball":
        return caption_volley(r, plan)
    L = lambda s: r[s]["name"]  # noqa: E731
    head, sub = plan.get("cover", ["", ""])
    a, h = r["away_score"], r["home_score"]
    lines = [head]
    if sub:
        lines.append(sub.replace("　", "\n"))
    lines.append("")
    lines.append(f"{L('away')} {a} : {h} {L('home')}（終場）")
    per = "｜".join(f"{p['label'].replace('OT2', '二延').replace('OT', '延長')} {p['away_pts']}-{p['home_pts']}" for p in r["periods"])
    lines.append(per)
    for side in ("away", "home"):
        box = sorted(r.get("box", {}).get(side, []), key=lambda x: -x["pts"])
        if box:
            b = box[0]
            lines.append(f"{L(side)}｜{b['name']} {b['pts']}分 {b['reb']}籃板 {b['ast']}助攻")
    where = r.get("venue") or ""
    if r.get("attendance"):
        where += f"・觀眾 {r['attendance']:,} 人"
    lines.append(f"{r['date'].replace('-', '/')} {where}".strip())
    lines.append("")
    lines.append("滑看各節重點、數據、得分王與戰績 →")
    league = r.get("league_label", "TPBL")
    tags = [league, "台灣籃球", L("away").replace(" ", ""), L("home").replace(" ", "")]
    lines.append(" ".join("#" + t for t in tags[:HASHTAG_MAX]))
    lines.append("（非官方帳號・數據來源：聯盟官網）")
    return "\n".join(lines)[:2100]


# ---------------------------------------------------------------- publish
def jpegs(folder):
    from PIL import Image
    out = []
    for p in sorted(folder.glob("*.png")):
        j = p.with_suffix(".jpg")
        if not j.exists():
            Image.open(p).convert("RGB").save(j, quality=92)
        out.append(j)
    return out


def raw_url(path, sha):
    repo = os.environ.get("GITHUB_REPOSITORY", "Antonio-1110/tw-sports-feed")
    return f"https://raw.githubusercontent.com/{repo}/{sha}/{path.relative_to(ROOT).as_posix()}"


def wait_ready(cid, tries=30):
    for _ in range(tries):
        s = call("GET", cid, fields="status_code").get("status_code")
        if s == "FINISHED":
            return
        if s in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"container {cid} {s}")
        time.sleep(4)
    raise RuntimeError(f"container {cid} not ready")


def publish_carousel(urls, text):
    kids = []
    for u in urls[:20]:
        kids.append(call("POST", f"{ig_user()}/media", image_url=u, is_carousel_item="true")["id"])
    for k in kids:
        wait_ready(k)
    parent = call("POST", f"{ig_user()}/media", media_type="CAROUSEL", children=",".join(kids), caption=text)["id"]
    wait_ready(parent)
    return call("POST", f"{ig_user()}/media_publish", creation_id=parent)["id"]


def prepare():
    """Before commit: make JPEGs for result folders that still need publishing."""
    done = set(json.loads((STATE / "published_ig.json").read_text()) if (STATE / "published_ig.json").exists() else [])
    for f in sorted(OUT.glob("*")):
        if f.is_dir() and f.name not in done:
            jpegs(f)


HOLD_HOURS = 4   # a later game waits at most this long after an earlier game's tip-off


def _signature(text):
    """(final-score line, game date) of a result caption: what identifies a game among the account's posts."""
    lines = [x.strip() for x in (text or "").split("\n")]
    score = next((x for x in lines if x.endswith("（終場）")), None)
    date = next((x[:10] for x in lines if re.match(r"\d{4}/\d{2}/\d{2}", x)), None)
    return (score, date) if score and date else None


def live_results():
    """{signature: media} of the account's recent result posts."""
    page = call("GET", f"{ig_user()}/media", fields="id,caption,timestamp", limit=50)
    return {s: m for m in page["data"] if (s := _signature(m.get("caption")))}


def waiting_for_earlier(start_iso):
    """True if a game that started earlier the same day is not posted yet and is still worth waiting for."""
    cache_p, posted_p = STATE / "schedule_cache.json", STATE / "posted_results.json"
    if not cache_p.exists():
        return False
    posted = {str(x) for x in json.loads(posted_p.read_text())} if posted_p.exists() else set()
    start = dt.datetime.fromisoformat(start_iso)
    now = dt.datetime.now()
    for e in json.loads(cache_p.read_text()):
        es = dt.datetime.fromisoformat(e["start"])
        if es.date() == start.date() and es < start and e["key"] not in posted and now - es < dt.timedelta(hours=HOLD_HOURS):
            print("  earlier game not posted yet:", e["key"], e["start"])
            return True
    return False


def results():
    pub_path = STATE / "published_ig.json"
    if not pub_path.exists():
        # first run: everything rendered before publishing existed counts as handled
        pub_path.write_text(json.dumps(sorted(f.name for f in OUT.glob("*") if f.is_dir()), indent=1))
        print("initialised published list with existing folders; nothing posted")
        return
    done = json.loads(pub_path.read_text())
    live = os.environ.get("IG_PUBLISH", "").strip().lower() in ("on", "true", "1", "yes")
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    today = dt.date.today()
    ready, failed = [], []
    for f in OUT.glob("*"):
        if f.is_dir() and f.name not in done and (f / "data.json").exists():
            r_ = json.loads((f / "data.json").read_text(encoding="utf-8"))
            ready.append((f"{r_['date']}T{r_.get('time') or '00:00'}", f.name, f))
    ready.sort()                                          # earliest tip-off first
    last_pass = os.environ.get("LAST_PASS") == "1"        # no later pass in this run: hold nothing back
    att_path = STATE / "publish_attempts.json"            # folder -> failed tries (gate.py stops looping at its cap)
    attempts = json.loads(att_path.read_text()) if att_path.exists() else {}
    on_instagram = None                                   # read once per pass, when first needed

    def record(name, mid, game_date):
        done.append(name)
        pub_path.write_text(json.dumps(done, indent=1))   # at once: a later failure must not repost this one
        attempts.pop(name, None)
        ids_path = STATE / "ig_media_ids.json"            # folder -> Instagram media id (for later cleanup)
        ids = json.loads(ids_path.read_text()) if ids_path.exists() else {}
        ids[name] = {"id": mid, "game_date": game_date, "published": dt.datetime.now().isoformat(timespec="minutes")}
        ids_path.write_text(json.dumps(ids, ensure_ascii=False, indent=1))

    def fail(name):
        failed.append(name)
        if live:
            attempts[name] = attempts.get(name, 0) + 1

    unreadable = False
    for start, _, f in ready:
        if not last_pass and waiting_for_earlier(start):
            print("holding", f.name, "until an earlier game is posted")
            break                                         # keep everything after it in order too
        r = json.loads((f / "data.json").read_text(encoding="utf-8"))
        age = (today - dt.date.fromisoformat(r["date"])).days
        lookback = int(os.environ.get("LOOKBACK_DAYS") or 0)
        if age > max(MAX_AGE_DAYS, lookback):
            if age > max(CATCHUP_DAYS, lookback):
                print("too old, skipping", f.name)
                done.append(f.name)
                attempts.pop(f.name, None)
            else:
                print("too old for this run, left for the catch-up:", f.name)
            continue
        if (f / "CHECK_FAILED.txt").exists():           # failed the pre-publish visual check: never post it
            print("HELD (failed visual check)", f.name, "\n  " + (f / "CHECK_FAILED.txt").read_text(encoding="utf-8").strip().replace("\n", "\n  "))
            continue
        imgs = sorted(f.glob("*.jpg"))
        if not imgs:
            print("no jpgs yet (run prepare before commit)", f.name)
            fail(f.name)
            continue
        urls = [raw_url(p, sha) for p in imgs]
        try:
            plan = json.loads((f / "plan.json").read_text(encoding="utf-8")) if (f / "plan.json").exists() else {}
            text = caption(r, plan)
            print(f"--- {f.name} ({len(urls)} slides)\n{text}\n{urls[0]}")
            if not live:
                continue
            # a publish call can time out after Instagram accepted it, and a run can fail to save its state:
            # ask Instagram itself before posting
            sig = _signature(text)
            if sig and on_instagram is None and not unreadable:
                try:
                    on_instagram = live_results()
                except Exception as e:  # noqa: BLE001
                    unreadable = True
                    print("could not read the account's posts, posting nothing this pass:", _why(e))
            if unreadable:
                fail(f.name)
                continue
            if sig and sig in on_instagram:
                print("already on Instagram, recorded:", f.name, on_instagram[sig]["id"])
                record(f.name, on_instagram[sig]["id"], r["date"])
                continue
            mid = publish_carousel(urls, text)
            print("published", f.name, mid)
            record(f.name, mid, r["date"])
        except Exception as e:  # noqa: BLE001  (one post failing must not stop the others)
            print("publish failed", f.name, _why(e))   # retried next pass
            fail(f.name)
    pub_path.write_text(json.dumps(done, indent=1))
    if live:
        att_path.write_text(json.dumps(attempts, indent=1))
    if failed:
        sys.exit(f"not published: {', '.join(failed)}")


def check_token():
    """Daily: Meta ends the token's data access on a fixed date, and nothing else warns. Never prints the token."""
    tok = token()
    try:
        d = call("GET", "debug_token", input_token=tok)["data"]
    except Exception as e:  # noqa: BLE001
        sys.exit(f"token check failed: {_why(e)}")
    if d.get("is_valid") is False:
        sys.exit("IG_TOKEN is no longer valid: make a new one and update the repository secret")
    now = time.time()
    for key, what in (("expires_at", "token"), ("data_access_expires_at", "token's data access")):
        end = d.get(key) or 0                             # 0 = no end date
        if not end:
            continue
        days = int((end - now) // 86400)
        day = dt.datetime.fromtimestamp(end, dt.timezone(dt.timedelta(hours=8))).date()
        print(f"{what} ends {day} ({days} days left)")
        if end - now < TOKEN_WARN_DAYS * 86400:
            sys.exit(f"RENEW IG_TOKEN: the {what} ends {day}")


def story_container(jpg, url):
    """A ready-to-publish story container: the moving version if it was filmed (.mp4 next to the JPEG, sent
    straight to Instagram, so it is never committed), else, or if Instagram refuses it, the still at `url`."""
    mp4 = jpg.with_suffix(".mp4")
    if mp4.exists():
        try:
            cid = call("POST", f"{ig_user()}/media", media_type="STORIES", upload_type="resumable")["id"]
            r = requests.post(f"{UPLOAD}/{cid}", data=mp4.read_bytes(), timeout=180, headers={
                "Authorization": f"OAuth {token()}", "offset": "0", "file_size": str(mp4.stat().st_size)})
            if r.status_code >= 400 or not r.json().get("success"):
                raise RuntimeError(f"upload: HTTP {r.status_code} {r.text[:200]}")
            wait_ready(cid, tries=75)                     # Instagram re-encodes the video: allow 5 min
            return cid, "video"
        except RuntimeError as e:
            print("story video refused, posting the still:", e)
        except (requests.RequestException, ValueError) as e:
            print("story video upload failed, posting the still:", type(e).__name__)
    cid = call("POST", f"{ig_user()}/media", image_url=url, media_type="STORIES")["id"]
    wait_ready(cid)
    return cid, "still"


def stories():
    """Publish the stories pipeline.py storypub rendered (state/stories_due.json), after they are committed.
    A story whose game has already started is dropped instead of posted."""
    due_p, pub_p = STATE / "stories_due.json", STATE / "published_stories.json"
    due = json.loads(due_p.read_text()) if due_p.exists() else []
    published = json.loads(pub_p.read_text()) if pub_p.exists() else []
    if not due:
        print("stories: none due")
        return
    live = os.environ.get("IG_PUBLISH", "").strip().lower() in ("on", "true", "1", "yes")
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).replace(tzinfo=None)
    keep, failed = [], []
    for d in due:
        if d["key"] in published:
            continue
        if dt.datetime.fromisoformat(d["tipoff"]) <= now:
            print("story too late, dropped:", d["key"])
            continue
        url = raw_url(ROOT / d["path"], sha)
        print("story:", d["key"], url)
        if not live:
            keep.append(d)
            continue
        try:
            cid, kind = story_container(ROOT / d["path"], url)
            mid = call("POST", f"{ig_user()}/media_publish", creation_id=cid)["id"]
            print("story published:", d["key"], mid, kind)
            published.append(d["key"])
            pub_p.write_text(json.dumps(published[-500:], indent=1))   # at once: never repost this one
        except Exception as e:  # noqa: BLE001  (one story failing must not stop the others)
            print("story publish failed (retried next run):", d["key"], _why(e))
            keep.append(d)
            failed.append(d["key"])
    due_p.write_text(json.dumps(keep, ensure_ascii=False, indent=1))
    pub_p.write_text(json.dumps(published[-500:], indent=1))
    if failed:
        sys.exit(f"stories not published: {', '.join(failed)}")


CLEANUP_DAYS = 28   # result posts older than this are removed from Instagram


def cleanup():
    """Delete game-result carousels older than CLEANUP_DAYS. Dry run (list only) unless IG_DELETE=on.
    Only posts whose caption contains 「（終場）」 (our result captions) are ever touched."""
    live = os.environ.get("IG_DELETE", "").strip().lower() in ("on", "true", "1", "yes")
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=CLEANUP_DAYS)
    after, old = None, []
    for _ in range(20):                                  # pages of 50
        params = {"fields": "id,caption,timestamp,media_type", "limit": 50}
        if after:
            params["after"] = after
        page = call("GET", f"{ig_user()}/media", **params)
        for m in page.get("data", []):
            ts = dt.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z")
            if ts < cutoff and "（終場）" in (m.get("caption") or ""):
                old.append((m["id"], ts, (m.get("caption") or "").split("\n")[0][:30]))
        after = page.get("paging", {}).get("cursors", {}).get("after")
        if not page.get("paging", {}).get("next"):
            break
    print(f"cleanup: {len(old)} result posts older than {CLEANUP_DAYS} days", "(deleting)" if live else "(dry run)")
    for mid, ts, head in old:
        print(" ", mid, ts.date(), head)
        if live:
            try:
                call("DELETE", mid)
                print("   deleted")
            except RuntimeError as e:
                print("   delete failed:", e)
                break


def _all_media():
    after, out = None, []
    for _ in range(20):
        params = {"fields": "id,caption,timestamp,media_type,permalink", "limit": 50}
        if after:
            params["after"] = after
        page = call("GET", f"{ig_user()}/media", **params)
        out += page.get("data", [])
        after = page.get("paging", {}).get("cursors", {}).get("after")
        if not page.get("paging", {}).get("next"):
            break
    return out


def list_media():
    """Print every post, newest first (id, time, type, first caption line, link)."""
    for m in _all_media():
        head = (m.get("caption") or "").split("\n")[0][:40]
        print("post:", m["id"], m["timestamp"], m.get("media_type"), "|", head, "|", m.get("permalink"))


def delete_one():
    """Delete exactly one post, named by MEDIA_ID, and only if it belongs to our account."""
    mid = os.environ.get("MEDIA_ID", "").strip()
    ours = {m["id"]: m for m in _all_media()}
    if not mid or mid not in ours:
        sys.exit(f"MEDIA_ID {mid!r} is not one of this account's posts; nothing deleted")
    m = ours[mid]
    print("deleting:", mid, m["timestamp"], (m.get("caption") or "").split("\n")[0][:40], m.get("permalink"))
    print("result:", call("DELETE", mid))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    {"check": check, "results": results, "prepare": prepare, "cleanup": cleanup, "list": list_media, "delete": delete_one, "stories": stories, "token": check_token}[cmd]()
