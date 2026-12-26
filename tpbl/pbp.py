"""
Play-by-play analysis for TPBL games.

Source: GET https://api.tpbl.basketball/api/games/{id}/broadcasts
  {"rounds": [{"round": 1, "events": [...]}, ...], "score_events": [...]}
Each event: order (sort key), quarter, event_quarter_time (ms LEFT in the period),
is_score_event, event_type (TwoPointer/ThreePointer/FreeThrow/...), event_outcome
(Made/Missed/AndOne/...), team{id}, player{id,name,...}, current_points{home_team{id,points},
away_team{id,points}} = the score BEFORE this event.
Verified on game 27561: replaying made shots reproduces the final score exactly (110-107);
an "AndOne" event is the made 2 (the free throw is logged separately).
"""
from __future__ import annotations

POINTS = {"ThreePointer": 3, "TwoPointer": 2, "FreeThrow": 1}
MADE = {"Made", "AndOne"}


def _points(e) -> int:
    return POINTS.get(e.get("event_type"), 0) if e.get("event_outcome") in MADE else 0


def _clock(ms):
    s = int(round((ms or 0) / 1000))
    return f"{s // 60}:{s % 60:02d}"


def analyze(broadcasts: dict) -> dict | None:
    """Derived game-flow facts. Returns None if there is no usable play-by-play."""
    events = [e for r in broadcasts.get("rounds", []) for e in r.get("events", [])]
    events.sort(key=lambda e: e["order"])
    scoring = [e for e in events if e.get("is_score_event") and _points(e)]
    if not scoring:
        return None
    home_id = scoring[0]["current_points"]["home_team"]["id"]
    h = a = 0
    last_leader = 0               # who led most recently (+1 home / -1 away), ties don't reset it
    prev_d = 0
    lead_changes = ties = 0
    largest = {"home": 0, "away": 0}
    largest_at = {"home": None, "away": None}
    run = {"side": None, "pts": 0, "start": None}
    best_run = {"side": None, "pts": 0, "start": None, "end": None}
    best_run_side = {}            # per team: its best unanswered run of the game
    best_run_q = {}               # per quarter: best unanswered run that started and ended in it
    timeline = []                 # (quarter, ms_left, home, away) after each basket
    last_change = None            # last time the lead changed hands
    swings_q = {}                 # per quarter: lead changes + ties (is it really back-and-forth?)
    for e in scoring:
        p = _points(e)
        side = "home" if e["team"]["id"] == home_id else "away"
        if side == "home":
            h += p
        else:
            a += p
        q, t = e["quarter"], e["event_quarter_time"]
        timeline.append((q, t, h, a))
        d = h - a
        nl = (d > 0) - (d < 0)
        if nl != 0:
            # a lead change = the lead passes to the other team, directly or through a tie
            if last_leader != 0 and nl != last_leader:
                lead_changes += 1
                swings_q[q] = swings_q.get(q, 0) + 1
                last_change = {"quarter": q, "ms_left": t, "side": side, "score": (h, a)}
            last_leader = nl
        if d == 0 and prev_d != 0:
            ties += 1
            swings_q[q] = swings_q.get(q, 0) + 1
        prev_d = d
        if d > largest["home"]:
            largest["home"], largest_at["home"] = d, (q, t)
        if -d > largest["away"]:
            largest["away"], largest_at["away"] = -d, (q, t)
        # unanswered runs
        if run["side"] == side:
            run["pts"] += p
        else:
            run = {"side": side, "pts": p, "start": (q, t)}
        if run["pts"] > best_run["pts"]:
            best_run = {"side": side, "pts": run["pts"], "start": run["start"], "end": (q, t)}
        if run["pts"] > best_run_side.get(side, {"pts": 0})["pts"]:
            best_run_side[side] = {"side": side, "pts": run["pts"], "start": run["start"], "end": (q, t)}
        if run["start"][0] == q and run["pts"] > best_run_q.get(q, {"pts": 0})["pts"]:
            best_run_q[q] = {"side": side, "pts": run["pts"], "start": run["start"], "end": (q, t)}

    winner = "home" if h > a else "away"
    loser = "away" if winner == "home" else "home"
    # clutch: last 5 minutes of Q4/OT with the margin within 5 at some point
    clutch = any(q >= 4 and t <= 300_000 and abs(hh - aa) <= 5 for q, t, hh, aa in timeline)
    return {
        "final": (h, a),
        "lead_changes": lead_changes,
        "ties": ties,
        "largest_lead": largest,
        "largest_lead_at": largest_at,
        "winner_max_deficit": largest[loser],          # biggest in-game deficit the winner overcame
        "best_run": best_run,
        "best_run_by_side": best_run_side,
        "best_run_by_quarter": {str(k): v for k, v in best_run_q.items()},
        "swings_by_quarter": {str(k): v for k, v in swings_q.items()},
        "last_lead_change": last_change,
        "clutch": clutch,
        "n_events": len(events),
    }


def describe_time(q, ms_left):
    label = {1: "首節", 2: "次節", 3: "第三節", 4: "末節"}.get(q, "延長賽")
    return f"{label}剩 {_clock(ms_left)}"
