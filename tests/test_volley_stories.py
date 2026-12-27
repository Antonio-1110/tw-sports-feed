"""Upcoming-game stories for the volleyball leagues: TPVL and 企業排球聯賽 (men + women)."""
import datetime as dt
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
for p in ("", "sources", "render", "tpbl"):
    sys.path.insert(0, str(ROOT / p))

import preview  # noqa: E402
import story_timing as st  # noqa: E402
import tpvl  # noqa: E402
import tvl  # noqa: E402
import volley_preview as vp  # noqa: E402

T = dt.datetime.fromisoformat


def tp(slug, start, away, home, a=None, h=None, **kw):
    return {"slug": slug, "start_time": start, "away": away, "home": home, "away_sets": a, "home_sets": h,
            "venue": "ntus", "competition": "regular", "postponed": False,
            "status": "scheduled" if a is None else "final", **kw}


def ent(gid, gender, date, time, away, home, a=0, h=0, venue="彰化縣立體育館", hc="#ac2518", ac="#0a4951"):
    return {"id": gid, "gender": gender, "date": date, "time": time, "away": away, "home": home, "away_sets": a,
            "home_sets": h, "venue": venue, "home_color": hc, "away_color": ac,
            "status": "final" if 3 in (a, h) else "scheduled"}


HAWKS, WIN, EAST = "tsg-skyhawks", "taichung-winstreak", "taipei-east-power"


def test_tpvl_item_form_meetings_and_story():
    sched = [tp("g1", "2026-12-05T13:30", HAWKS, WIN, 3, 1), tp("g2", "2026-12-06T13:30", WIN, HAWKS, 3, 2),
             tp("g3", "2026-12-12T13:30", EAST, WIN, 0, 3), tp("g4", "2026-12-20T13:30", HAWKS, WIN)]
    now = T("2026-12-19T15:30")
    items = vp.tpvl_items(sched, now)
    assert [g["game_id"] for g in items] == ["tpvl-g4"]
    g = items[0]
    assert g["form"]["home"] == {"wins": 2, "losses": 1, "streak_type": "W", "streak": 2, "last5": "LWW"}
    assert [(m["winner"], m["winner_pts"], m["loser_pts"]) for m in g["h2h"]] == [("skyhawks", 3, 1), ("winstreak", 3, 2)]
    h = preview.story_html(g, items, now, asof=now)
    assert "TPVL 例行賽" in h and "國立臺灣體育運動大學體育館" in h and "主隊" in h and "TPBL" not in h
    assert "12/6 連莊以 3–2 勝出" in h and "連莊挑戰三連勝" in h
    assert [d[0]["game_id"] for d in st.plan(items, now, set())[0]] == ["tpvl-g4"]


def test_tpvl_postponed_unknown_venue_and_playoffs():
    now = T("2026-12-19T15:30")
    assert vp.tpvl_items([tp("g1", "2026-12-20T13:30", HAWKS, WIN, postponed=True)], now) == []
    g = vp.tpvl_items([tp("g1", "2026-12-20T13:30", HAWKS, WIN, venue="new-hall", competition="finals")], now)[0]
    assert g["venue"] == ""                                   # never the site's short code
    assert "例行賽" not in preview.story_html(g, [g], now, asof=now)


def test_tvl_story_names_teams_and_has_no_home_side():
    now = T("2026-12-19T15:30")
    sched = [ent(1, "women", "2026-12-12", "13:00", "義力營造", "高雄台電", 1, 3, venue="體育館|館"),
             ent(2, "men", "2026-12-20", "15:00", "三福產業", "屏東台電"),
             ent(2, "women", "2026-12-20", "13:00", "義力營造", "高雄台電", venue="體育館|館")]
    men, women = vp.tvl_items(sched, now)
    assert (men["game_id"], women["game_id"]) == ("tvl-men-2", "tvl-women-2")
    assert men["h2h"] == [] and len(women["h2h"]) == 1 and women["venue"] == "體育館"
    h = preview.story_html(women, [men, women], now, asof=now)
    assert "企業排球聯賽 女子組" in h and "高雄台電" in h and "#ac2518" in h
    assert not any(w in h for w in ("主隊", "客隊", "主場"))


def test_tvl_playoff_placeholders_are_skipped_and_alike_colours_split():
    now = T("2026-12-19T15:30")
    assert vp.tvl_items([ent(1, "men", "2026-12-20", "13:00", "L.112", "W.110", venue=None, hc="", ac="")], now) == []
    g = vp.tvl_items([ent(1, "men", "2026-12-20", "13:00", "屏東台電", "雲林美津濃", hc="#003883", ac="#0b304b")], now)[0]
    assert g["home"]["color"] == "#003883" and g["away"]["color"] == "#9aa3ad"


def test_streak_wording_for_a_name_ending_in_the_same_character():
    now = T("2026-12-19T15:30")
    sched = [ent(i, "women", f"2026-12-0{i}", "13:00", "義力營造", "新北中纖", 0, 3) for i in (1, 2, 3)]
    items = vp.tvl_items(sched + [ent(9, "women", "2026-12-20", "13:00", "義力營造", "高雄台電")], now)
    assert "義力拚止住三連敗" in preview.storylines(items[0], items, now)


def test_stories_are_due_for_every_league_the_schedule_cache_writes():
    for key, league in (("tpvl-g4", "tpvl"), ("tvl-women-9", "tvl")):
        cache = [{"key": key, "league": league, "start": "2026-12-20T13:00"}]
        assert st.any_due_from_cache(cache, T("2026-12-19T15:30"), set())["key"] == key


def test_saved_league_pages_give_stories():
    pages = ROOT / "probe" / "out"
    games = tpvl.parse_schedule((pages / "tpvl_matches_now.html").read_text(encoding="utf-8"))
    assert [g["venue"] for g in vp.tpvl_items(games, T("2027-01-08T20:00"))] == \
        ["國立臺灣體育運動大學體育館", "新竹市立體育館", "國立臺灣體育運動大學體育館", "新竹市立體育館"]
    games = tvl.parse_schedule((pages / "tvl_mix.html").read_text(encoding="utf-8"), "all")
    items = vp.tvl_items(games, T("2027-01-08T20:00"))
    assert len(items) == 6 and all(g["venue"] and g["home"]["color"] for g in items)
