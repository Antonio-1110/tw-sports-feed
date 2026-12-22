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
    # the home side (11, fewer) leads: its number is white and its bar is at full strength
    away_num, home_num = re.findall(r'font-size:60px;color:([^"]+)"', row)
    assert home_num == "#fff" and away_num != "#fff"
    assert re.search(r"background:#222222;opacity:1;", row) and re.search(r"background:#111111;opacity:0?\.55", row)


def test_players_page_has_three_per_team():
    html = R.players_slide(basketball())
    assert html.count("得分前三") == 2
    assert len(re.findall(r'class="anton" style="width:140px', html)) == 6


@pytest.mark.parametrize("fixture", ["tpbl_game.json", "tpvl_game.json"])
def test_standings_text_large(fixture):
    html = R.standings_slide(load(fixture))
    assert html and min(text_sizes(html)) >= R.MIN_TEXT


def test_standings_worst_case_columns_fixed():
    """Double-digit records, 12-game streaks and a 12.5 games-behind still use the fixed column widths."""
    r = load("tpbl_game.json")
    for t in r["standings"]["rows"]:
        t["w"], t["l"], t["streak"] = t["w"] + 20, t["l"] + 15, "12連勝"
    html = R.standings_slide(r)
    assert html.count("width:160px;text-align:center;font-size:38px") == len(r["standings"]["rows"])
    assert "white-space:nowrap" in html


def test_standings_note_shortened():
    assert R.short_note("積分：3-0／3-1 勝得 3 分、3-2 勝得 2 分、2-3 敗得 1 分") == "積分：3-0、3-1 勝 3 分・3-2 勝 2 分・2-3 敗 1 分"


def test_every_team_colour_is_readable_on_dark_inner_pages():
    import render as R
    for key, (name, main, acc) in R.TEAM_STYLE.items():
        assert R.contrast(R.visible(main, 3.0)) >= 3.0, name
        assert R.contrast(R.visible(acc, 4.5)) >= 4.5, name
    assert R.visible("#e0ae00", 3.0) == "#e0ae00"          # bright colours stay as they are


def test_progress_dots_mark_the_current_page():
    import re
    import render as R
    html = R.progress_dots(3, 5, {"league": "plg"})
    widths = re.findall(r"width:(\d+)px", html)
    assert widths == ["14", "14", "44", "14", "14"] and 'data-dots="3/5"' in html
