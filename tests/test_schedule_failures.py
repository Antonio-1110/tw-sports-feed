"""A league site that is down must not look like "no games"; PLG playoffs must be read."""
import datetime as dt
import json
import pathlib
import sys

import pytest
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
for p in ("", "sources", "tpbl", "render"):
    sys.path.insert(0, str(ROOT / p))

import pipeline  # noqa: E402
import plg  # noqa: E402
import plg_adapter  # noqa: E402
import preview  # noqa: E402
import tpvl  # noqa: E402
import tvl  # noqa: E402


def row(gid, md, away, home, a="", h="", tm="19:00"):
    return f"""<div class="match_row"><a href="/game/{gid}">x</a>
<div class="match_row_datetime"><h5>{md}</h5><h6>{tm}</h6></div>
<span class="PC_only fs14">{away}</span><span class="PC_only fs14">{home}</span>
<h6 class="PC_only ff8bit">{a}</h6><h6 class="PC_only ff8bit">{h}</h6></div>"""


def http_error(status):
    r = requests.Response()
    r.status_code = status
    return requests.HTTPError(response=r)


def fake_site(monkeypatch, pages):
    """pages: {phase: html or exception}; a phase not given answers with an empty page."""
    def get(path, **kw):
        phase = next(ph for ph, p in plg.PAGES.items() if path.startswith(p))
        got = pages.get(phase, "")
        if isinstance(got, Exception):
            raise got
        return type("R", (), {"text": got})()
    monkeypatch.setattr(plg, "get", get)
    monkeypatch.setattr(plg, "_season_start", lambda: 2026)


@pytest.mark.parametrize("phase,error", [("regular", requests.ConnectionError()), ("regular", http_error(404)),
                                         ("finals", requests.Timeout()), ("playoffs", http_error(503))])
def test_outage_is_raised(monkeypatch, phase, error):
    fake_site(monkeypatch, {phase: error})
    with pytest.raises(requests.RequestException):
        plg.schedule()


def test_playoff_pages_are_read_by_season_and_may_be_missing(monkeypatch):
    fake_site(monkeypatch, {"regular": row(1, "11/01", "勇士", "領航猿", 90, 80), "playin": http_error(404),
                            "finals": row(900, "06/05", "勇士", "領航猿") + row(901, "待定", "", "")})
    asked = []
    real = plg.get
    monkeypatch.setattr(plg, "get", lambda p, **kw: (asked.append(p), real(p))[1])
    games = plg.schedule()
    assert [(g["id"], g["phase"], g["date"]) for g in games] == [(1, "regular", "2026-11-01"), (900, "finals", "2027-06-05")]
    assert asked[-2:] == ["/schedule-playoffs/2026-27", "/schedule-finals/2026-27"]


REGULAR = row(1, "11/01", "勇士", "領航猿", 90, 80) + row(2, "11/08", "領航猿", "勇士", 101, 99)
PLAYOFF = row(800, "05/20", "勇士", "領航猿", 70, 88) + row(801, "05/22", "勇士", "領航猿") + row(802, "05/30", "待定", "待定")


def test_playoff_game_is_a_result_and_leaves_records_and_table_alone(monkeypatch):
    fake_site(monkeypatch, {"regular": REGULAR, "playoffs": PLAYOFF})
    sched = plg.schedule()
    game = next(g for g in sched if g["id"] == 800)
    assert game["status"] == "COMPLETED" and game["phase"] == "playoffs"

    res = {"game_id": 800, "home_score": 88, "away_score": 70, "periods": [], "players": {"home": [], "away": []},
           "checks": {}, "is_final": True}
    assert plg_adapter.to_result(res, game, sched)["form"] == {}
    regular_only = [g for g in sched if g["phase"] == "regular"]
    after = pipeline.plg_standings(sched, game)["rows"]
    assert after == pipeline.plg_standings(regular_only, game)["rows"]
    assert plg_adapter.form(sched, "勇士", "9999", 0) == plg_adapter.form(regular_only, "勇士", "9999", 0)


def test_playoff_story_label_record_and_undecided_opponent(monkeypatch):
    fake_site(monkeypatch, {"regular": REGULAR, "playoffs": PLAYOFF})
    items = plg_adapter.preview_items(plg.schedule(), dt.datetime(2027, 5, 21, 23, 0), 10)
    assert [x["game_id"] for x in items] == ["plg-801"]            # 待定 vs 待定 gets no story
    g = items[0]
    assert preview.league_label(g) == "PLG 季後賽"
    assert preview.league_label({**g, "phase": "finals"}) == "PLG 總冠軍賽"
    assert g["form"]["home"] == {"wins": 1, "losses": 1, "streak_type": None, "streak": 0, "last5": "LW"}
    assert "季後賽" in preview.story_html(g, items, dt.datetime(2027, 5, 21, 23, 0))


SOON = (dt.datetime.now() + dt.timedelta(days=2)).replace(hour=19, minute=0, second=0, microsecond=0)
CACHED = {"key": "plg-5", "id": 5, "league": "plg", "start": SOON.isoformat(timespec="minutes")}


@pytest.fixture
def site(monkeypatch, tmp_path):
    """Temporary state; TPBL and the volleyball sites answer, each with one upcoming game."""
    monkeypatch.setattr(pipeline, "STATE", tmp_path)
    monkeypatch.setattr(pipeline, "FAILED", [])
    when = SOON.isoformat(timespec="minutes")
    monkeypatch.setattr(pipeline.tpbl, "season_games", lambda: [{"id": 7, "gamed_at": when, "status": "SCHEDULED",
                                                                "game_date": when[:10]}])
    monkeypatch.setattr(tpvl, "schedule", lambda: [{"slug": "g1", "start_time": when, "status": "scheduled"}])
    monkeypatch.setattr(tvl, "schedule", lambda *a: [])
    (tmp_path / "schedule_cache.json").write_text(json.dumps([CACHED]))
    return tmp_path


def cached(state):
    return sorted(e["key"] for e in json.loads((state / "schedule_cache.json").read_text()))


def test_plg_outage_keeps_the_cached_games_and_is_reported(monkeypatch, site):
    fake_site(monkeypatch, {"regular": requests.ConnectionError()})
    pipeline.write_schedule_cache()
    assert cached(site) == ["7", "plg-5", "tpvl-g1"]
    assert pipeline.FAILED == ["plg schedule cache"]


def test_empty_page_while_games_were_expected_is_a_failure(monkeypatch, site):
    fake_site(monkeypatch, {})
    pipeline.write_schedule_cache()
    assert "plg-5" in cached(site) and pipeline.FAILED == ["plg schedule cache"]


def test_plg_outage_fails_the_results_run_and_other_leagues_still_post(monkeypatch, site):
    fake_site(monkeypatch, {"regular": requests.ConnectionError()})
    ran = []
    for name in ("run_tpbl_results", "run_tpvl_results", "run_tvl_results"):
        monkeypatch.setattr(pipeline, name, lambda *a, name=name: ran.append(name))
    for name in ("run_history", "prune_outputs"):
        monkeypatch.setattr(pipeline, name, lambda *a: None)
    with pytest.raises(SystemExit) as stop:
        pipeline.run_results()
    assert "plg schedule" in str(stop.value) and len(ran) == 3 and "plg-5" in cached(site)
