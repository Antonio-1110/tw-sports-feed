"""
Cover styles: everything that belongs to a team must be drawn in that team's colours.

Each team-owned element in a design carries data-team="away"/"home". For every style and for
games where the star player is on the winning OR the losing side, we check:
  * no element tagged for one team uses the other team's colours,
  * the star player's block is tagged with the star's own team (the 忻沃克 / 夢想家 bug),
  * names and scores of both teams are present and tagged,
  * every style shows the league tab (league name + date) and the handle,
  * team names and scores are set large enough to read on a phone.

Run:  python -m pytest tests -q
"""
import copy
import pathlib
import re
import sys

import pytest
from bs4 import BeautifulSoup

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "render"), str(ROOT / "tpbl")]
import designs  # noqa: E402
import render as R  # noqa: E402

HEX = re.compile(r"#[0-9a-fA-F]{6}\b")


def basketball(star_side="away"):
    """Dreamers (green) lose 107:109 to Aquas (blue); the top scorer plays for star_side."""
    p = lambda a, h, ta, th, lab: {"label": lab, "away_pts": a, "home_pts": h, "away_total": ta, "home_total": th}  # noqa: E731
    box_star = {"name": "忻沃克", "pts": 27, "reb": 8, "ast": 2}
    other = {"name": "洛斯柯", "pts": 26, "reb": 5, "ast": 2}
    return {
        "game_id": 1, "date": "2026-12-06", "weekday": "(日)", "venue": "高雄巨蛋", "attendance": 5857,
        "away": {"name": "福爾摩沙夢想家", "key": "dreamers"}, "home": {"name": "高雄全家海神", "key": "aquas"},
        "away_score": 107, "home_score": 109,
        "periods": [p(37, 30, 37, 30, "Q1"), p(30, 30, 67, 60, "Q2"), p(22, 23, 89, 83, "Q3"), p(18, 26, 107, 109, "Q4")],
        "box": {star_side: [box_star], ("home" if star_side == "away" else "away"): [other]},
    }


def volleyball(star_side="home"):
    sets = [(25, 22), (25, 17), (24, 26), (25, 19)]
    tot, per = [0, 0], []
    for i, (a, h) in enumerate(sets, 1):
        tot[0 if a > h else 1] += 1
        per.append({"label": f"S{i}", "away_pts": a, "home_pts": h, "away_total": tot[0], "home_total": tot[1]})
    return {
        "game_id": "tvl-men-1", "league": "tvl-men", "sport": "volleyball", "date": "2026-12-05", "weekday": "(六)",
        "venue": "臺灣體大", "attendance": None,
        "away": {"name": "美津濃", "key": "mizuno", "short": "美津濃", "color": "#0b3a8c"},
        "home": {"name": "三福", "key": "sunford", "short": "三福", "color": "#e02020"},
        "away_score": 3, "home_score": 1, "periods": per,
        "box": {star_side: [{"name": "吳昱辰", "points": 21, "attack": 15, "block": 5, "ace": 1}]},
    }


COVER = ("海神末節逆轉夢想家", "忻沃克 27 分，TPBL生涯新高　海神四連勝，本季最長")


def palette(t):
    """Every colour a design may derive from one team's colours."""
    m, a = t["main"].lower(), t["acc"].lower()
    out = {m, a, designs.on_light(t["main"]).lower(), designs.on_dark(t["main"]).lower(),
           designs.on_light(t["acc"]).lower(), R._lighten(t["main"], .35).lower(), R._lighten(t["main"], .45).lower(),
           designs.glow(t["main"]).lower()}
    return out


def cases():
    for style, fn in designs.STYLES:
        for name, r in [("bb-star-loser", basketball("away")), ("bb-star-winner", basketball("home")),
                        ("vb-star-loser", volleyball("home")), ("vb-star-winner", volleyball("away"))]:
            yield pytest.param(style, fn, r, id=f"{style}-{name}")


@pytest.mark.parametrize("style,fn,r", list(cases()))
def test_team_elements_use_own_colours(style, fn, r):
    g = designs.game_from(copy.deepcopy(r), COVER)
    soup = BeautifulSoup(fn(g), "html.parser")
    own = {s: palette(g[s]) for s in ("away", "home")}
    for el in soup.select("[data-team]"):
        side = el["data-team"]
        assert side in ("away", "home"), f"{style}: bad data-team {side!r}"
        other = "home" if side == "away" else "away"
        foreign = own[other] - own[side]
        for c in HEX.findall(el.get("style", "")):
            assert c.lower() not in foreign, f"{style}: {side} element uses {other}'s colour {c}: {el.get_text(' ', strip=True)[:40]}"


@pytest.mark.parametrize("style,fn,r", list(cases()))
def test_star_is_drawn_with_star_team(style, fn, r):
    g = designs.game_from(copy.deepcopy(r), COVER)
    if not g["star"]:
        return
    soup = BeautifulSoup(fn(g), "html.parser")
    for el in soup.find_all(string=re.compile(re.escape(g["star"]["name"]))):
        tagged = el.find_parent(attrs={"data-team": True})
        if el.find_parent(attrs={"data-team": True}) is None and g["star"]["name"] in g["sub"]:
            continue          # the neutral subline may also name the player
        assert tagged is not None, f"{style}: star name not tagged with a team"
        assert tagged["data-team"] == g["star"]["side"], f"{style}: star of {g['star']['side']} drawn as {tagged['data-team']}"


@pytest.mark.parametrize("style,fn", designs.STYLES)
def test_both_teams_named_and_scored(style, fn):
    g = designs.game_from(basketball(), COVER)
    html = fn(g)
    text = BeautifulSoup(html, "html.parser").get_text(" ")
    for s in ("away", "home"):
        assert g[s]["short"] in text, f"{style}: {s} name missing"
        assert str(g[s]["score"]) in text, f"{style}: {s} score missing"
    sides = {el["data-team"] for el in BeautifulSoup(html, "html.parser").select("[data-team]")}
    assert sides == {"away", "home"}, f"{style}: team elements tagged for {sides}"


@pytest.mark.parametrize("style,fn", designs.STYLES)
@pytest.mark.parametrize("r", [basketball(), volleyball()], ids=["tpbl", "tvl-men"])
def test_league_bar_present(style, fn, r):
    g = designs.game_from(copy.deepcopy(r), COVER)
    html = fn(g)
    for part in designs.LEAGUE_NAME[g["league"]].split():          # 企業聯賽 / 男子組 sit on two lines
        assert part in html
    assert f'data-league-tab="{g["league"]}"' in html and "@pro_sport.taiwan" in html


@pytest.mark.parametrize("style,fn", designs.STYLES)
def test_text_sizes_readable(style, fn):
    """No text below 30px anywhere on a cover (the handle is 32px; details >= 36px)."""
    g = designs.game_from(basketball(), COVER)
    sizes = [int(x) for x in re.findall(r"font-size:(\d+)px", fn(g))]
    assert min(sizes) >= 30, f"{style}: smallest text {min(sizes)}px"


def test_star_on_losing_team_regression():
    """忻沃克 plays for 夢想家 (the losing side here): style 04 must colour him green, not blue."""
    g = designs.game_from(basketball("away"), COVER)
    soup = BeautifulSoup(designs.sportspaper(g), "html.parser")
    block = soup.find(string=re.compile("忻沃克")).find_parent(attrs={"data-team": True})
    assert block["data-team"] == "away"
    assert g["away"]["main"].lower() in block["style"].lower()
    assert g["home"]["main"].lower() not in block["style"].lower()


def test_rotation_avoids_repeats():
    hist = []
    seen = []
    for i in range(30):
        r = {"game_id": i, "league": ["tpbl", "plg", "tpvl", "tvl-men"][i % 4]}
        st = R.pick_style(r, hist, has_star=True)
        assert st not in [h["style"] for h in hist[-4:]], "style repeated within 5 posts"
        hist.append({"game_id": i, "style": st, "league": r["league"], "phrases": []})
        seen.append(st)
    assert set(seen) == {k for k, _ in designs.STYLES}, "every style gets used"


def test_rotation_skips_star_styles_without_box_score():
    for i in range(20):
        assert R.pick_style({"game_id": i}, [], has_star=False) not in designs.NEEDS_STAR


def test_team_blocks_carry_their_own_pattern():
    """Besides colour, each team's colour blocks carry its texture (render.TEAM_PATTERN)."""
    g = designs.game_from(basketball(), COVER)
    html = dict(designs.STYLES)["stack"](g)
    soup = BeautifulSoup(html, "html.parser")
    for s in ("away", "home"):
        want = R.team_pattern(g[s]["key"]).split(";")[0]
        assert any(want in (el.get("style") or "") for el in soup.select(f'[data-team="{s}"]')), s


def test_team_badge_styles_the_name_itself():
    html = R.team_badge("aquas", "海神", "#0b65cd")
    assert html.count("海神") == 1 and ">海<" not in html            # the name once, no extra monogram
    assert "#0b65cd" in html and R.team_pattern("aquas").split(";")[0] in html
