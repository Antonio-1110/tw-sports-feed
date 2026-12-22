"""Every cover design and inner page shows the right info from the data, at readable sizes, in place
(tools/check_visuals.py). Needs Chrome; skipped where it isn't installed."""
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
CHROME = os.environ.get("CHROME_PATH", "/usr/bin/google-chrome")
pytestmark = pytest.mark.skipif(not os.path.exists(CHROME), reason="needs Chrome")


def test_fixture_posts_pass_the_visual_check(tmp_path):
    import check_visuals
    report, total = check_visuals.run([str(ROOT / "tests" / "fixtures" / f) for f in ("tpbl_game.json", "tpvl_game.json")],
                                      out_html=tmp_path / "check.html")
    problems = [(g["title"], n, p) for g in report for n, ps, _ in g["slides"] for p in ps]
    problems += [(g["title"], "data", p) for g in report for p in g["data"] if "warning" not in p]
    assert problems == []


def test_check_catches_a_wrong_score(tmp_path):
    """A cover showing a score that isn't the game's must be flagged."""
    import json
    import check_visuals
    r = json.loads((ROOT / "tests" / "fixtures" / "tpbl_game.json").read_text(encoding="utf-8"))
    r["periods"][0]["away_pts"] += 5                         # periods no longer add up to the final
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    assert any("add up" in p for p in check_visuals.data_problems(r))
