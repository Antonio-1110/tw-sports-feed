"""Rendered geometry: text stays inside Instagram's safe zones and doesn't collide (tools/layout_audit.py).
Needs Chrome; skipped where it isn't installed."""
import json
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
CHROME = os.environ.get("CHROME_PATH", "/usr/bin/google-chrome")
pytestmark = pytest.mark.skipif(not os.path.exists(CHROME), reason="needs Chrome")

INTENDED = ("cover:riso",)          # riso prints the score twice, offset, on purpose


@pytest.fixture(scope="module")
def page():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        yield b.new_page(viewport={"width": 1080, "height": 1350})
        b.close()


@pytest.mark.parametrize("fixture", ["tpbl_game.json", "tpvl_game.json"])
def test_result_posts_inside_safe_zones(page, fixture):
    import layout_audit
    found = layout_audit.audit_result(ROOT / "tests" / "fixtures" / fixture, page)
    bad = {k: v for k, v in found.items()
           if not (k in INTENDED and all(p.startswith("overlap") for p in v))}
    assert bad == {}


def test_story_inside_safe_zones(page):
    import layout_audit
    items = json.loads((ROOT / "fixtures" / "upcoming_week.json").read_text(encoding="utf-8"))
    page.set_viewport_size({"width": 1080, "height": 1920})
    assert layout_audit.audit_story(items, page) == []
