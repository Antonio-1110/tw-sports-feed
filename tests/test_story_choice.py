"""The cover names the night's big performance, and the caption says what the cover may not."""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tpbl")]

import captions  # noqa: E402
import narrative  # noqa: E402


def kings_aquas():
    return json.loads((ROOT / "tests/fixtures/tpbl_kings_aquas_20270102.json").read_text(encoding="utf-8"))


def caption_of(r):
    return captions.caption(r, {"cover": list(narrative.plan(r)["cover"])})


def test_cover_names_the_35_point_game():
    head, sub = narrative.plan(kings_aquas())["cover"]
    assert sub == "貝西里 35 分 15 籃板"          # not 蘇文儒's 10-rebound season high
    assert "湯瑪士" not in head + sub             # he lost: never on the cover


def test_caption_names_the_losing_players_record():
    text = caption_of(kings_aquas())
    assert text.startswith("TPBL｜")
    assert "新北國王｜湯瑪士 25 籃板，打破 TPBL 單場紀錄" in text.split("（終場）")[0]


def fact(kind, score, player, text, side="home"):
    return {"kind": kind, "score": score, "side": side, "player": player, "head": text + "頭", "sub": text}


@pytest.mark.parametrize("other", [fact("run", 6, None, "海神一波 14–0 攻勢"), fact("seesaw", 6, None, "全場 12 次領先易手"),
                                   fact("season_reb", 5, "蘇文儒", "蘇文儒 10 籃板，本季新高")])
def test_big_game_outranks_lesser_facts(other):
    r = kings_aquas()
    r["angles"] = [other]
    assert narrative.plan(r)["cover"][1].startswith("貝西里 35 分")


def test_records_and_ended_streaks_stay_first():
    r = kings_aquas()
    r["angles"] = [fact("streak_end", 9, None, "海神終止五連敗")]
    head, sub = narrative.plan(r)["cover"]
    assert head == "海神終止五連敗頭" and sub.startswith("貝西里")
    r["angles"] = [fact("team_record_pts", 10, None, "打破 TPBL 單場 130 分紀錄"), fact("team_record_tpm", 10, None, "打破紀錄二")]
    assert narrative.plan(r)["cover"][1] == "打破紀錄二　貝西里 35 分 15 籃板"   # record first


def test_his_own_points_high_is_kept():
    r = kings_aquas()
    r["angles"] = [fact("career_pts", 8, "貝西里", "貝西里 35 分，TPBL生涯新高")]
    assert narrative.plan(r)["cover"][1] == "貝西里 35 分，TPBL生涯新高"


def test_big_game_without_history_facts():
    r = kings_aquas()
    r["angles"] = []                               # PLG has none
    assert narrative.plan(r)["cover"][1].startswith("貝西里 35 分 15 籃板")


@pytest.mark.parametrize("league,name", [("tvl-men", "企業排球聯賽 男子組"), ("tvl-women", "企業排球聯賽 女子組"), ("tpvl", "TPVL")])
def test_volleyball_caption_names_league_and_division(league, name):
    r = {"sport": "volleyball", "league": league, "date": "2027-01-02", "venue": "v", "away_score": 3, "home_score": 0,
         "away": {"name": "屏東台電"}, "home": {"name": "雲林美津濃"}, "periods": [{"away_pts": 25, "home_pts": 20}] * 3}
    assert captions.caption(r, {"cover": ["台電直落三擊退美津濃", ""]}).split("\n")[0] == f"{name}｜台電直落三擊退美津濃"


def test_plg_caption_opens_with_the_league():
    r = kings_aquas()
    r["league"], r["league_label"] = "plg", "PLG"
    assert caption_of(r).startswith("PLG｜")
