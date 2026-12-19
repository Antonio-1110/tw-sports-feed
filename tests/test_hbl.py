"""HBL collector parsers, on pages from this season (115學年度) as hbl.com.tw draws them.

The fixtures hold real games: 2026-12-19 複賽 高苑工商 96:94 錦和高中 (match 18866) and the 2026-10-31 資格賽
cards, including an overtime game. Set HBL_LIVE=1 to also run one game against the live site.
"""
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "sources"))
import hbl  # noqa: E402

FX = ROOT / "fixtures" / "hbl"


def read(name):
    return (FX / name).read_text(encoding="utf-8")


def game_18866():
    return hbl.result(hbl.match_header(read("match_18866.html")),
                      hbl.box(read("box_18866_away.html")), hbl.box(read("box_18866_home.html")))


# ---------------------------------------------------------------- schedule page
def test_standings_groups_and_rows():
    groups = hbl.standings(read("schedule_981.html"))
    assert [g["group"] for g in groups] == ["男生A組", "男生B組"]
    a = groups[0]["rows"]
    assert [r["team"] for r in a] == ["松山高中", "彰縣成功", "光復高中", "能仁家商", "南湖高中", "高苑工商"]
    assert a[0] == {"rank": 1, "team": "松山高中", "team_id": 15816, "gp": 5, "w": 4, "l": 1, "pct": "80.0%",
                    "gb": 0.0, "streak": "W4"}
    assert a[1]["streak"] == "L1" and a[2]["gb"] == 1.0
    assert all(r["w"] + r["l"] == r["gp"] for g in groups for r in g["rows"])


def test_date_tabs():
    assert hbl.date_tabs(read("schedule_981.html"))[-2:] == [("12/19（週六）", 2), ("12/20（週日）", 2)]


def test_game_cards():
    gs = hbl.games(read("schedule_981.html"))
    assert [g["id"] for g in gs] == [18866, 18867]
    g = gs[0]
    assert g["start"] == "2026-12-19T10:30" and g["game_no"] == "031" and g["final"]
    assert g["venue"] == "新竹縣立體育館 - 新竹縣立體育館"
    assert (g["away"], g["away_score"], g["home"], g["home_score"]) == ("高苑工商", 96, "錦和高中", 94)
    assert g["away_periods"] == [24, 25, 20, 27] and g["periods"] == ["Q1", "Q2", "Q3", "Q4"]


def test_overtime_card_and_period_sums():
    gs = {g["id"]: g for g in hbl.games(read("schedule_952.html"))}
    ot = gs[17750]
    assert ot["periods"] == ["Q1", "Q2", "Q3", "Q4", "OT1"]
    assert (ot["away"], ot["away_score"], ot["home"], ot["home_score"]) == ("和平高中", 65, "新民高中", 68)
    for g in gs.values():
        assert sum(g["away_periods"]) == g["away_score"] and sum(g["home_periods"]) == g["home_score"]


# ---------------------------------------------------------------- box scores
def test_box_player_lines():
    b = hbl.box(read("box_18866_away.html"))
    assert len(b["players"]) == 12 and sum(p["starter"] for p in b["players"]) == 5
    p = next(p for p in b["players"] if p["name"] == "謝存鋐")
    assert p["number"] == "7" and p["starter"] and p["seconds"] == 38 * 60 + 13
    assert (p["pts"], p["fg"], p["fg3"], p["fg2"], p["ft"]) == (33, [11, 20], [2, 6], [9, 14], [9, 10])
    assert (p["reb"], p["ast"], p["tov"], p["plus_minus"], p["eff"]) == (4, 2, 4, 1, 26)


def test_box_dnp_rare_characters_and_negatives():
    b = hbl.box(read("box_18866_away.html"))
    dnp = next(p for p in b["players"] if p["name"] == "陳昊")
    assert dnp["dnp"] and dnp["seconds"] is None and dnp["pts"] == 0
    assert any(p["name"] == "李岦𣽊" for p in b["players"])          # CJK extension B character kept
    assert next(p for p in b["players"] if p["name"] == "李尚諭")["eff"] == -5


def test_box_team_row_totals_and_checks():
    for name, pts, team_reb in (("box_18866_away.html", 96, 3), ("box_18866_home.html", 94, 4),
                                ("box_17747_away.html", 83, 2)):
        b = hbl.box(read(name))
        assert b["totals"]["pts"] == pts and b["team"]["reb"] == team_reb
        assert b["checks"] == {"points": True, "rebounds": True, "lines": True}


def test_box_check_fails_when_a_line_is_missing():
    html = read("box_18866_away.html").replace("<tr><td>7</td><td>*謝存鋐</td>", "<tr><td>7</td><td></td>")
    assert not hbl.box(html)["checks"]["points"]


# ---------------------------------------------------------------- match page and result
def test_match_header():
    h = hbl.match_header(read("match_18866.html"))
    assert (h["away"], h["away_id"], h["home"], h["home_id"]) == ("高苑工商", 15767, "錦和高中", 15698)
    assert (h["away_score"], h["home_score"], h["final"]) == (96, 94, True)
    assert h["start"] == "2026-12-19T10:30" and h["game_no"] == "031"
    assert h["venue"] == "新竹縣立體育館 · 新竹縣立體育館"
    assert h["away_periods"] == [24, 25, 20, 27] and h["home_periods"] == [24, 19, 29, 22]


def test_result_is_final_only_when_everything_adds_up():
    r = game_18866()
    assert r["is_final"] and all(r["checks"].values())
    swapped = hbl.result(hbl.match_header(read("match_18866.html")),
                         hbl.box(read("box_18866_home.html")), hbl.box(read("box_18866_away.html")))
    assert not swapped["is_final"] and not swapped["checks"]["away_score"]


# ---------------------------------------------------------------- standouts and leaders
def test_standouts_from_a_real_game():
    r = game_18866()
    r["id"] = 18866
    s = hbl.standouts([r])
    top = s[0]
    assert (top["name"], top["team"], top["pts"], top["won"]) == ("謝存鋐", "高苑工商", 33, True)
    assert top["tags"] == ["top_scorer", "big_game"]
    dd = next(x for x in s if x["name"] == "陳界安")                # 13 points, 12 rebounds
    assert dd["tags"] == ["double_double"]
    assert next(x for x in s if x["team"] == "錦和高中")["name"] == "顏呈睿"   # 14, their top scorer
    assert not any(x["name"] == "梅森高爾默" for x in s)            # 13 pts, 9 reb, 8 blk: no tag


def test_leaders_need_min_games_and_skip_dnp():
    r = game_18866()
    r["id"] = 18866
    assert hbl.leaders([r], min_games=2) == []
    one = hbl.leaders([r], min_games=1)
    assert one[0]["name"] == "謝存鋐" and one[0]["pts_pg"] == 33.0
    assert not any(x["name"] == "陳昊" for x in one)


# ---------------------------------------------------------------- optional live check
@pytest.mark.skipif(os.environ.get("HBL_LIVE") != "1", reason="set HBL_LIVE=1 to hit hbl.com.tw")
def test_live_game_adds_up():
    with hbl.Site() as site:
        r = hbl.fetch_game(site, 18866)
    assert r["is_final"], r["checks"]
    assert r["box"]["away"]["totals"]["pts"] == 96
