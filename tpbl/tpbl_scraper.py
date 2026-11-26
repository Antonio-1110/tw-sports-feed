"""
TPBL data scraper.

The TPBL website (tpbl.basketball) is a Nuxt front end that loads everything from
a public JSON API at https://api.tpbl.basketball/api. Reading the API is far more
reliable than parsing HTML: no layout changes, no JavaScript rendering.

Endpoints used (found by inspecting the site's network requests, Nov 2026):
  GET /seasons                     -> list of seasons, one has status IN_PROGRESS
  GET /seasons/{season_id}/games   -> every game of the season (schedule + final score)
  GET /games/{game_id}             -> one game (also has referees)
  GET /games/{game_id}/stats       -> per-quarter team stats and full player box score

Usage:
  python tpbl_scraper.py schedule --date 2026-11-27        # games on a date
  python tpbl_scraper.py upcoming --days 3                 # next 3 days
  python tpbl_scraper.py game 27560                        # normalized result JSON
  python tpbl_scraper.py watch 27560 --interval 120        # poll until box score is final
  python tpbl_scraper.py game 27560 --fixture fixtures/game_27560.json   # offline

The site updates late, so `watch` keeps polling until the box score is complete and
consistent (quarter scores add up to the final score, player points add up to team
points) before it hands the data to the rest of the pipeline.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from typing import Any

API = "https://api.tpbl.basketball/api"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; tw-sports-feed/0.1)",
    "Accept": "application/json",
    "Referer": "https://tpbl.basketball/",
}
TZ = dt.timezone(dt.timedelta(hours=8))  # Taiwan time; API times are local

# English names for captions / file names, keyed by the API's meta.alt_name
TEAM_EN = {
    "dreamers": "Formosa Dreamers",
    "lioneers": "Hsinchu Lioneers",
    "kings": "New Taipei Kings",
    "dea": "New Taipei CTBC DEA",
    "aquas": "Kaohsiung Aquas",
    "mars": "Taipei Taishin Mars",
    "leopards": "Taoyuan Leopards",
}


# --------------------------------------------------------------------------- HTTP
class FetchError(RuntimeError):
    pass


def get_json(path: str, retries: int = 4, backoff: float = 2.0) -> Any:
    """GET an API path with retries. Raises FetchError after the last attempt."""
    import requests  # imported here so offline/fixture mode needs no dependency

    url = API + path
    last = None
    for attempt in range(retries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=20)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:
                raise FetchError(f"404 for {url}")
            last = f"HTTP {r.status_code}"
        except FetchError:
            raise
        except Exception as e:  # network error, bad JSON
            last = repr(e)
        time.sleep(backoff * (2 ** attempt))
    raise FetchError(f"Failed {url}: {last}")


# ----------------------------------------------------------------------- schedule
def current_season_id() -> int:
    seasons = get_json("/seasons")
    live = [s for s in seasons if s.get("status") == "IN_PROGRESS"]
    pick = live[0] if live else max(seasons, key=lambda s: s["started_at"])
    return pick["id"]


def season_games(season_id: int | None = None) -> list[dict]:
    sid = season_id or current_season_id()
    games = get_json(f"/seasons/{sid}/games")
    return sorted(games, key=lambda g: g["gamed_at"])  # API order is not by date


def schedule_item(g: dict) -> dict:
    h, a = g["home_team"], g["away_team"]
    done = g["status"] == "COMPLETED"
    return {
        "game_id": g["id"],
        "date": g["game_date"],
        "time": g["game_time"][:5],
        "weekday": g.get("game_day_of_week"),
        "venue": g["venue"],
        "status": g["status"],
        "is_live": g.get("is_live", False),
        "home": team_ref(h),
        "away": team_ref(a),
        "home_score": h.get("won_score") if done else None,
        "away_score": a.get("won_score") if done else None,
        "live_stream_url": (g.get("meta") or {}).get("live_stream_url"),
        "ticket_url": (g.get("meta") or {}).get("ticket_url"),
    }


def team_ref(t: dict) -> dict:
    alt = (t.get("meta") or {}).get("alt_name")
    return {
        "id": t["id"],
        "name": t["name"],
        "key": alt,
        "name_en": TEAM_EN.get(alt, alt),
        "logo": (t.get("meta") or {}).get("logo"),
    }


def games_on(date: str, games: list[dict] | None = None) -> list[dict]:
    games = games if games is not None else season_games()
    return [schedule_item(g) for g in games if g["game_date"] == date]


def upcoming(days: int = 3, games: list[dict] | None = None) -> list[dict]:
    games = games if games is not None else season_games()
    today = dt.datetime.now(TZ).date()
    end = today + dt.timedelta(days=days)
    out = []
    for g in games:
        d = dt.date.fromisoformat(g["game_date"])
        if today <= d <= end and g["status"] != "COMPLETED":
            out.append(schedule_item(g))
    return out


# ------------------------------------------------------------------- game result
def _n(v) -> int:
    """Stat value -> int. DNP players have no stat keys at all."""
    return int(v) if isinstance(v, (int, float)) else 0


def _played(p: dict) -> bool:
    return isinstance(p.get("time_on_court"), (int, float)) and p["time_on_court"] > 0


def _player_line(p: dict) -> dict:
    return {
        "name": p["name"],
        "number": p.get("number"),
        "starter": p.get("is_starting", False),
        "minutes": round(_n(p.get("time_on_court")) / 60, 1),
        "pts": _n(p.get("score")),
        "reb": _n(p.get("rebounds")),
        "ast": _n(p.get("assists")),
        "stl": _n(p.get("steals")),
        "blk": _n(p.get("blocks")),
        "tov": _n(p.get("turnovers")),
        "fg": p.get("field_goals"),
        "three": p.get("three_pointers"),
        "ft": p.get("free_throws"),
        "plus_minus": _n(p.get("plus_minus")),
        "pir": _n(p.get("pir")),
    }


def _top(players: list[dict], key: str) -> list[dict]:
    """All players tied for the top value of `key` (ties are common per quarter)."""
    if not players:
        return []
    best = max(p[key] for p in players)
    if best <= 0:
        return []
    return [p for p in players if p[key] == best]


def normalize_result(game: dict, stats: dict, form: dict | None = None) -> dict:
    """Turn the raw API objects into the shape the templates and captions use."""
    side = {"home": stats["home_team"], "away": stats["away_team"]}
    out = schedule_item(game)
    out["form"] = form  # record + streak after this game, or None if unknown
    out["attendance"] = _int_or_none((game.get("meta") or {}).get("visitors"))
    out["recap_url"] = (game.get("meta") or {}).get("recap")

    # quarter by quarter (round 5+ = overtime)
    rounds = sorted(int(k) for k in side["home"]["teams"]["rounds"])
    periods = []
    for r in rounds:
        hr = side["home"]["teams"]["rounds"][str(r)]
        ar = side["away"]["teams"]["rounds"][str(r)]
        period = {
            "period": r,
            "label": f"Q{r}" if r <= 4 else f"OT{r - 4}" if r > 5 else "OT",
            "home_pts": _n(hr.get("won_score")),
            "away_pts": _n(ar.get("won_score")),
            "home_total": _n(hr.get("total_won_score")),
            "away_total": _n(ar.get("total_won_score")),
            "top_scorers": {},
            "stats": {},
        }
        for s, rr in (("home", hr), ("away", ar)):
            period["stats"][s] = {k: rr.get(k) for k in (
                "field_goals", "field_goals_percentage", "three_pointers", "free_throws", "rebounds",
                "steals", "turnovers", "points_in_paint", "fast_break_points", "second_chance_points")}
        for s in ("home", "away"):
            ps = [
                _player_line(p)
                for p in side[s]["players"]["rounds"].get(str(r), {}).values()
                if _played(p)
            ]
            period.setdefault("players", {})[s] = [
                {k: x[k] for k in ("name", "number", "pts", "reb", "ast", "stl", "blk", "fg", "three")} for x in ps
            ]
            period["top_scorers"][s] = [
                {"name": p["name"], "number": p["number"], "pts": p["pts"]}
                for p in _top(ps, "pts")
            ]
        periods.append(period)
    out["periods"] = periods

    # team totals and player box score
    out["team_stats"] = {}
    out["box"] = {}
    out["leaders"] = {}
    for s in ("home", "away"):
        t = side[s]["teams"]["total"]
        out["team_stats"][s] = {
            k: t.get(k)
            for k in (
                "field_goals", "field_goals_percentage", "three_pointers",
                "three_pointers_percentage", "free_throws", "rebounds", "assists",
                "steals", "blocks", "turnovers", "points_in_paint",
                "fast_break_points", "second_chance_points",
            )
        }
        lines = [_player_line(p) for p in side[s]["players"]["total"].values() if _played(p)]
        lines.sort(key=lambda p: (-p["pts"], -p["pir"]))
        out["box"][s] = lines
        out["leaders"][s] = {
            k: [{"name": p["name"], "number": p["number"], k: p[k]} for p in _top(lines, k)]
            for k in ("pts", "reb", "ast")
        }

    out["storylines"] = storylines(out)
    out["checks"] = consistency_checks(out)
    out["is_final"] = out["status"] == "COMPLETED" and all(out["checks"].values())
    return out


def _int_or_none(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def storylines(r: dict) -> list[str]:
    """Plain facts derived from the data, for the caption writer to choose from.
    Every line is computed, never guessed, so an LLM can't add wrong numbers."""
    lines = []
    hs, as_ = r["home_score"], r["away_score"]
    if hs is None:
        return lines
    win = "home" if hs > as_ else "away"
    lose = "away" if win == "home" else "home"
    margin = abs(hs - as_)
    W, L = r[win]["name"], r[lose]["name"]

    # biggest lead the winner held at the end of a quarter, and comeback attempts
    leads = [
        (p["label"], (p[f"{win}_total"] - p[f"{lose}_total"])) for p in r["periods"]
    ]
    best_q, best_lead = max(leads, key=lambda x: x[1])
    if best_lead >= 10 and best_lead - margin >= 8:
        lines.append(
            f"{W} led by {best_lead} after {best_q}, {L} cut it to {margin} by the end"
        )
    if any(lead < 0 for _, lead in leads[:-1]):
        lines.append(f"{W} came from behind after trailing at the end of a quarter")

    # lopsided quarters (runs)
    for bq in r["periods"]:
        diff = bq["home_pts"] - bq["away_pts"]
        if abs(diff) >= 8:
            who = r["home"]["name"] if diff > 0 else r["away"]["name"]
            lines.append(f"{who} won {bq['label']} {max(bq['home_pts'], bq['away_pts'])}-{min(bq['home_pts'], bq['away_pts'])}")

    # standout individual lines
    for s in ("home", "away"):
        for p in r["box"][s][:3]:
            if p["pts"] >= 20 and p["reb"] >= 10:
                lines.append(f"{p['name']} ({r[s]['name']}) double-double: {p['pts']} pts {p['reb']} reb")
            elif p["pts"] >= 20:
                lines.append(f"{p['name']} ({r[s]['name']}) scored {p['pts']}")
    for pr in r["periods"]:
        for s in ("home", "away"):
            for p in pr["top_scorers"][s]:
                if p["pts"] >= 10:
                    lines.append(f"{p['name']} ({r[s]['name']}) scored {p['pts']} in {pr['label']}")

    # team stat gaps
    ts = r["team_stats"]
    reb_gap = _n(ts[win]["rebounds"]) - _n(ts[lose]["rebounds"])
    if reb_gap >= 8:
        lines.append(f"{W} out-rebounded {L} {ts[win]['rebounds']}-{ts[lose]['rebounds']}")
    for s in ("home", "away"):
        pct = float(ts[s]["three_pointers_percentage"] or 0)
        if pct < 30:
            lines.append(f"{r[s]['name']} shot {ts[s]['three_pointers']} from three ({pct}%)")
    return lines


def consistency_checks(r: dict) -> dict:
    """The site posts partial box scores first. Only treat data as final when it adds up."""
    checks = {"has_periods": len(r["periods"]) >= 4}
    if r["home_score"] is None or not r["periods"]:
        checks["final_score_known"] = False
        return checks
    checks["final_score_known"] = True
    checks["periods_sum_home"] = sum(p["home_pts"] for p in r["periods"]) == r["home_score"]
    checks["periods_sum_away"] = sum(p["away_pts"] for p in r["periods"]) == r["away_score"]
    checks["box_sum_home"] = sum(p["pts"] for p in r["box"]["home"]) == r["home_score"]
    checks["box_sum_away"] = sum(p["pts"] for p in r["box"]["away"]) == r["away_score"]
    return checks


def team_form(games: list[dict], team_id: int, division_id: int, upto: str) -> dict:
    """Record and current streak in one division (e.g. regular season only),
    counting completed games up to and including `upto` (gamed_at string)."""
    seq = []
    for g in sorted(games, key=lambda x: x["gamed_at"]):
        if g["status"] != "COMPLETED" or g["division_id"] != division_id or g["gamed_at"] > upto:
            continue
        for side in ("home_team", "away_team"):
            t = g[side]
            if t["id"] == team_id:
                seq.append("W" if t["won_score"] > t["lost_score"] else "L")
    streak_type, streak = (seq[-1], 0) if seq else (None, 0)
    for x in reversed(seq):
        if x != streak_type:
            break
        streak += 1
    return {"wins": seq.count("W"), "losses": seq.count("L"), "streak_type": streak_type, "streak": streak}


def preview_items(days: int = 8, games: list[dict] | None = None, now: dt.datetime | None = None) -> list[dict]:
    """Upcoming regular-season games within `days`, each with both teams' current record, streak,
    last-5 form and this season's earlier meetings — the input for render/preview.py."""
    games = games if games is not None else season_games()
    now = now or dt.datetime.now(TZ)
    end = now.date() + dt.timedelta(days=days)
    done = [g for g in games if g["status"] == "COMPLETED"]
    out = []
    for g in games:
        d = dt.date.fromisoformat(g["game_date"])
        if g["status"] == "COMPLETED" or not (now.date() <= d <= end):
            continue
        item = schedule_item(g)
        div = g["division_id"]
        item["form"] = {}
        for side in ("home", "away"):
            f = team_form(games, g[f"{side}_team"]["id"], div, now.strftime("%Y-%m-%d %H:%M:%S"))
            seq = []
            for x in done:
                if x["division_id"] != div:
                    continue
                for k in ("home_team", "away_team"):
                    if x[k]["id"] == g[f"{side}_team"]["id"]:
                        seq.append("W" if x[k]["won_score"] > x[k]["lost_score"] else "L")
            f["last5"] = "".join(seq[-5:])
            item["form"][side] = f
        ids = {g["home_team"]["id"], g["away_team"]["id"]}
        item["h2h"] = []
        for x in done:
            if x["division_id"] == div and {x["home_team"]["id"], x["away_team"]["id"]} == ids:
                w, l = (x["home_team"], x["away_team"]) if x["home_team"]["won_score"] > x["away_team"]["won_score"] \
                    else (x["away_team"], x["home_team"])
                item["h2h"].append({"date": x["game_date"], "winner": w["meta"]["alt_name"], "winner_pts": w["won_score"],
                                    "loser": l["meta"]["alt_name"], "loser_pts": w["lost_score"]})
        out.append(item)
    return out


def fetch_result(game_id: int) -> dict:
    game = get_json(f"/games/{game_id}")
    stats = get_json(f"/games/{game_id}/stats")
    games = season_games()
    form = {
        side: team_form(games, game[f"{side}_team"]["id"], game["division_id"], game["gamed_at"])
        for side in ("home", "away")
    }
    return normalize_result(game, stats, form)


def watch(game_id: int, interval: int = 120, max_hours: float = 6.0) -> dict:
    """Poll until the game is COMPLETED and the box score passes every check."""
    deadline = time.time() + max_hours * 3600
    while True:
        try:
            r = fetch_result(game_id)
            if r["is_final"]:
                return r
            failing = [k for k, v in r["checks"].items() if not v]
            print(f"[{dt.datetime.now(TZ):%H:%M}] status={r['status']} waiting on {failing}", file=sys.stderr)
        except FetchError as e:
            print(f"[{dt.datetime.now(TZ):%H:%M}] {e}", file=sys.stderr)
        if time.time() > deadline:
            raise TimeoutError(f"game {game_id} not final after {max_hours}h")
        time.sleep(interval)


# ---------------------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("schedule"); s.add_argument("--date", required=True)
    u = sub.add_parser("upcoming"); u.add_argument("--days", type=int, default=3)
    g = sub.add_parser("game"); g.add_argument("game_id", type=int); g.add_argument("--fixture")
    pv = sub.add_parser("preview"); pv.add_argument("--days", type=int, default=8)
    w = sub.add_parser("watch"); w.add_argument("game_id", type=int)
    w.add_argument("--interval", type=int, default=120); w.add_argument("--max-hours", type=float, default=6)
    a = ap.parse_args(argv)

    if a.cmd == "schedule":
        res = games_on(a.date)
    elif a.cmd == "upcoming":
        res = upcoming(a.days)
    elif a.cmd == "preview":
        res = preview_items(a.days)
    elif a.cmd == "game":
        if a.fixture:
            with open(a.fixture, encoding="utf-8") as f:
                fx = json.load(f)
            res = normalize_result(fx["game"], fx["stats"], fx.get("form"))
        else:
            res = fetch_result(a.game_id)
    else:
        res = watch(a.game_id, a.interval, a.max_hours)
    json.dump(res, sys.stdout, ensure_ascii=False, indent=2)
    print()


if __name__ == "__main__":
    main()
