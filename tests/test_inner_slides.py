"""Inner pages (quarters, team stats, top scorers, positions): big text, fits overtime."""
import copy
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "render"), str(ROOT / "tpbl")]
import narrative  # noqa: E402
import render as R  # noqa: E402

FX = pathlib.Path(__file__).parent / "fixtures"


def load(name):
    return json.loads((FX / name).read_text(encoding="utf-8"))


def basketball(ot=0):
    r = load("tpbl_game.json")
    for k in range(ot):
        p = copy.deepcopy(r["periods"][-1])
        p.update(label=f"OT{k + 1}", period=5 + k, away_pts=8, home_pts=8,
                 away_total=r["periods"][-1]["away_total"] + 8, home_total=r["periods"][-1]["home_total"] + 8)
        r["periods"].append(p)
    r["_plan"] = narrative.plan(r)
    return r


def text_sizes(html):
    html = re.sub(r'<div class="brand".*?</div>', "", html, flags=re.S)       # the small handle is exempt
    return [int(x) for x in re.findall(r"font-size:(\d+)px", html)]


def slides():
    b = basketball()
    v = load("tpvl_game.json")
    return {"quarters": R.quarters_slide(b), "basket_compare": R.basket_compare(b), "basket_players": R.players_slide(b),
            "volley_compare": R.volley_compare(v), "volley_players": R.players_slide(v, volley=True),
            "positions": R.positions_slide(v), "quarters_2ot": R.quarters_slide(basketball(ot=2))}


@pytest.mark.parametrize("name", list(slides()))
def test_no_small_text(name):
    sizes = text_sizes(slides()[name])
    assert min(sizes) >= R.MIN_TEXT, f"{name}: {min(sizes)}px text"


def test_all_quarters_listed_including_overtime():
    html = R.quarters_slide(basketball(ot=2))
    for lab in ("首節", "次節", "第三節", "末節"):
        assert lab in html
    assert html.count("border-top:3px solid") == 6


def test_turnovers_fewer_is_better():
    A, H = ("A", "#111111", "#aaaaaa"), ("H", "#222222", "#bbbbbb")
    row = R._bars([("失誤", 12, 11, "12", "11")], A, H, 90)
    # the home side (11, fewer) is the one drawn in its team colour
    assert "color:#bbbbbb" in row and "color:#aaaaaa" not in row


def test_players_page_has_three_per_team():
    html = R.players_slide(basketball())
    assert html.count("得分前三") == 2
    assert len(re.findall(r'class="anton" style="width:140px', html)) == 6
