"""The cover tells how the winner won: the losing team's feats must never be its headline or subline."""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tpbl")]

import angles  # noqa: E402
import history  # noqa: E402
import narrative  # noqa: E402
import pbp  # noqa: E402


def fact(kind, score, side, text):
    return {"kind": kind, "score": score, "side": side, "player": None, "head": text, "sub": text}


def result(facts, away=97, home=83):
    """A four-quarter game, away team (國王) against home team (戰神)."""
    periods, at, ht = [], 0, 0
    for k in range(4):
        a, h = away // 4 + (k < away % 4), home // 4 + (k < home % 4)
        at, ht = at + a, ht + h
        periods.append({"label": f"Q{k + 1}", "away_pts": a, "home_pts": h, "away_total": at, "home_total": ht,
                        "top_scorers": {"away": [], "home": []}})
    return {"away": {"key": "kings", "name": "新北國王"}, "home": {"key": "mars", "name": "臺北台新戰神"},
            "away_score": away, "home_score": home, "periods": periods, "angles": facts}


def test_losing_teams_run_is_not_the_subline():
    r = result([fact("run", 6, "home", "戰神一波 14–0 攻勢"), fact("season_pts", 5, "away", "湯瑪士 21 分，本季新高")])
    assert narrative.plan(r)["cover"][1] == "湯瑪士 21 分，本季新高"


def test_losing_teams_record_is_not_the_headline():
    r = result([fact("team_record_tpm", 10, "home", "戰神25記三分創紀錄")])
    head, sub = narrative.plan(r)["cover"]
    assert "創紀錄" not in head + sub and "國王" in head


def test_winners_record_and_losers_losing_streak_stay():
    r = result([fact("team_record_pts", 10, "away", "國王創紀錄"), fact("losing_streak", 4, "home", "戰神吞五連敗")])
    assert narrative.plan(r)["cover"] == ("國王創紀錄", "戰神吞五連敗")


def basket(order, team, h, a, pts):
    return {"order": order, "is_score_event": True, "team": {"id": team}, "quarter": 1,
            "event_quarter_time": 600_000 - order, "h": h, "a": a, "pts": pts}


def test_pbp_keeps_each_teams_best_run(monkeypatch):
    monkeypatch.setattr(pbp, "_points", lambda e: e["pts"])
    seq = [(1, 3)] * 4 + [(2, 2)] * 7 + [(1, 3)]
    ev = [dict(basket(i, t, 0, 0, p), current_points={"home_team": {"id": 1}}) for i, (t, p) in enumerate(seq)]
    f = pbp.analyze({"rounds": [{"events": ev}]})
    assert f["best_run"]["pts"] == 14
    assert {s: v["pts"] for s, v in f["best_run_by_side"].items()} == {"home": 12, "away": 14}


GAMES = history.connect().execute("SELECT game_id, home_pts, away_pts FROM games").fetchall()


def test_every_past_game_reports_only_the_winners_run():
    db = history.connect()
    assert GAMES
    for g in GAMES:
        win = "home" if g["home_pts"] > g["away_pts"] else "away"
        assert all(a["side"] == win for a in angles.game_angles(db, g["game_id"]) if a["kind"] == "run"), g["game_id"]


@pytest.mark.parametrize("path", sorted((ROOT / "outputs/results").glob("tpbl-*/data.json")), ids=lambda p: p.parent.name)
def test_recent_posts_replanned(path):
    r = json.loads(path.read_text(encoding="utf-8"))
    win = "away" if r["away_score"] > r["home_score"] else "home"
    head, sub = narrative.plan(r)["cover"]
    print(path.parent.name, head, "|", sub)
    for a in r.get("angles", []):
        if a["side"] != win and a["kind"] != "losing_streak":
            assert a["head"] != head and a["sub"] not in sub
