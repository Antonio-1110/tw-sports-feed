"""
Calendar links for upcoming games, built from the scraper's schedule items
(tpbl_scraper.schedule_item / games_on / upcoming).

  google_url(g)            -> "Add to Google Calendar" link (works in any browser, Android)
  ics_for_games(games)     -> .ics text (Apple Calendar, Outlook); one game or many
  write_outputs(games, d)  -> per-game .ics files, per-team subscription feeds, links.json

Times on the TPBL API are Taiwan local time. Games are booked as 2.5 hours.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import urllib.parse

TZ = dt.timezone(dt.timedelta(hours=8))
GAME_LENGTH = dt.timedelta(hours=2, minutes=30)
TEAM_SHORT = {"lioneers": "攻城獅", "dreamers": "夢想家", "kings": "國王", "dea": "特攻",
              "aquas": "海神", "mars": "戰神", "leopards": "雲豹"}


def _start_end(g):
    start = dt.datetime.fromisoformat(f"{g['date']}T{g['time']}").replace(tzinfo=TZ)
    return start, start + GAME_LENGTH


def title(g):
    a = TEAM_SHORT.get(g["away"]["key"], g["away"]["name"])
    h = TEAM_SHORT.get(g["home"]["key"], g["home"]["name"])
    return f"TPBL｜{a} vs {h}"


def description(g):
    lines = [f"{g['away']['name']}（客）vs {g['home']['name']}（主）", f"地點：{g['venue']}"]
    if g.get("live_stream_url"):
        lines.append(f"直播：{g['live_stream_url']}")
    if g.get("ticket_url"):
        lines.append(f"購票：{g['ticket_url']}")
    return "\n".join(lines)


def google_url(g):
    start, end = _start_end(g)
    fmt = "%Y%m%dT%H%M%SZ"
    q = {
        "action": "TEMPLATE",
        "text": title(g),
        "dates": f"{start.astimezone(dt.timezone.utc):{fmt}}/{end.astimezone(dt.timezone.utc):{fmt}}",
        "details": description(g),
        "location": g["venue"],
        "ctz": "Asia/Taipei",
    }
    return "https://calendar.google.com/calendar/render?" + urllib.parse.urlencode(q)


def _esc(s):
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line):
    """RFC 5545: lines over 75 octets are folded with CRLF + space (never splitting a character)."""
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode("utf-8")) > 75:
            out.append(cur)
            cur = " " + ch
        else:
            cur += ch
    out.append(cur)
    return "\r\n".join(out)


def ics_for_games(games, cal_name="TPBL 賽程"):
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//tw-sports-feed//TPBL//ZH-TW",
             "CALSCALE:GREGORIAN", "METHOD:PUBLISH", f"X-WR-CALNAME:{_esc(cal_name)}",
             "X-WR-TIMEZONE:Asia/Taipei", "REFRESH-INTERVAL;VALUE=DURATION:PT6H",
             "X-PUBLISHED-TTL:PT6H"]
    for g in games:
        start, end = _start_end(g)
        lines += [
            "BEGIN:VEVENT",
            # stable UID: re-publishing updates the same event (time changes) instead of duplicating it
            f"UID:tpbl-{g['game_id']}@tw-sports-feed",
            f"DTSTAMP:{now}",
            f"DTSTART:{start.astimezone(dt.timezone.utc):%Y%m%dT%H%M%SZ}",
            f"DTEND:{end.astimezone(dt.timezone.utc):%Y%m%dT%H%M%SZ}",
            f"SUMMARY:{_esc(title(g))}",
            f"LOCATION:{_esc(g['venue'])}",
            f"DESCRIPTION:{_esc(description(g))}",
            "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:-PT1H", f"DESCRIPTION:{_esc(title(g))} 一小時後開打",
            "END:VALARM",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(l) for l in lines) + "\r\n"


def ics_name(g):
    """Readable, ASCII-only file name, e.g. tpbl-20261204-dea-vs-kings.ics (what phones show when saving it)."""
    from naming import game_slug
    return game_slug(g.get("league", "tpbl"), g["date"], g["away"]["key"], g["home"]["key"]) + ".ics"


def write_outputs(games, out_dir, base_url="https://YOUR_SITE"):
    """Writes:
      games/tpbl-YYYYMMDD-<away>-vs-<home>.ics   one-tap add for a single game
                             (games/<id>.ics also kept so links in older stories keep working)
      teams/<team>.ics       subscription feed with all of a team's remaining games
      league.ics             every remaining game
      links.json             per game: google link, ics link, subscribe links (for captions / the link page)
    `base_url` is where out_dir will be hosted (e.g. GitHub Pages)."""
    os.makedirs(f"{out_dir}/games", exist_ok=True)
    os.makedirs(f"{out_dir}/teams", exist_ok=True)
    links = {}
    teams = {}
    for g in games:
        body = ics_for_games([g], title(g))
        for name in (ics_name(g), f"{g['game_id']}.ics"):
            with open(f"{out_dir}/games/{name}", "w", encoding="utf-8", newline="") as f:
                f.write(body)
        for side in ("home", "away"):
            teams.setdefault(g[side]["key"], []).append(g)
        links[g["game_id"]] = {
            "title": title(g),
            "google": google_url(g),
            "ics": f"{base_url}/games/{ics_name(g)}",
            "subscribe": {g[s]["key"]: f"webcal://{base_url.split('://')[-1]}/teams/{g[s]['key']}.ics" for s in ("away", "home")},
        }
    for key, tg in teams.items():
        with open(f"{out_dir}/teams/{key}.ics", "w", encoding="utf-8", newline="") as f:
            f.write(ics_for_games(tg, f"{TEAM_SHORT.get(key, key)} 賽程"))
    with open(f"{out_dir}/league.ics", "w", encoding="utf-8", newline="") as f:
        f.write(ics_for_games(games, "TPBL 全部賽程"))
    with open(f"{out_dir}/links.json", "w", encoding="utf-8") as f:
        json.dump(links, f, ensure_ascii=False, indent=1)
    return links


if __name__ == "__main__":
    import sys
    games = json.load(open(sys.argv[1], encoding="utf-8"))  # output of: tpbl_scraper.py upcoming --days 14
    for gid, l in write_outputs(games, sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "https://YOUR_SITE").items():
        print(gid, l["title"], "\n ", l["google"][:110] + "…")
