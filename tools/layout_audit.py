"""
Measure where text lands on every slide, against Instagram's safe zones.

  feed posts (1080x1350): the profile grid shows a 3:4 crop, trimming ~34 px off each side, so
      text must stay at least SIDE px from the left and right edges (league bar text included);
      nothing may run off the canvas.
  stories (1080x1920): the top 250 px (progress bar, name) and bottom 250 px (reply bar) are covered.
  any slide: two separate text runs must not overlap.

  python tools/layout_audit.py outputs/results/<post>/data.json [...]   -> prints problems, exit 1 if any
"""
from __future__ import annotations

import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "render"))

SIDE = 40            # 34 px grid crop + a little air
STORY_TOP, STORY_BOTTOM = 250, 1920 - 250

# one rect per text run (each text node, split into its line boxes)
JS = r"""() => {
  const out = []; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const blocks = new Map();
  let n, i = 0;
  while ((n = w.nextNode())) {
    const t = n.textContent.trim(); if (!t) continue;
    const el = n.parentElement, cs = getComputedStyle(el), box = el.closest('div');
    if (!blocks.has(box)) blocks.set(box, blocks.size);
    if (cs.visibility === 'hidden' || cs.display === 'none' || parseFloat(cs.opacity) === 0) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    for (const b of r.getClientRects()) {
      if (b.width < 1 || b.height < 1) continue;
      // line boxes of big type are much taller than the ink: keep ~the glyph body around the middle
      const size = parseFloat(cs.fontSize), cy = (b.top + b.bottom) / 2;
      const half = Math.min(b.height / 2, size * (/[\u3400-\u9fff]/.test(t) ? 0.44 : 0.37));
      out.push({id: i, text: t.slice(0, 24), x0: b.left, y0: cy - half, x1: b.right, y1: cy + half, size, blk: blocks.get(box)});
    }
    i++;
  }
  return out;
}"""


def problems(rects, w, h, story=False):
    out = []
    for r in rects:
        if r["x0"] < -0.5 or r["y0"] < -0.5 or r["x1"] > w + 0.5 or r["y1"] > h + 0.5:
            out.append(f"off canvas: {r['text']!r} ({r['x0']:.0f},{r['y0']:.0f})-({r['x1']:.0f},{r['y1']:.0f})")
        elif not story and (r["x0"] < SIDE or r["x1"] > w - SIDE):
            out.append(f"in grid crop (<{SIDE}px from side): {r['text']!r} x {r['x0']:.0f}-{r['x1']:.0f}")
        if story and (r["y0"] < STORY_TOP or r["y1"] > STORY_BOTTOM):
            out.append(f"under story UI: {r['text']!r} y {r['y0']:.0f}-{r['y1']:.0f}")
    for i, a in enumerate(rects):              # overlaps between different text runs (2 px tolerance)
        for b in rects[i + 1:]:
            if a["id"] == b["id"] or a["blk"] == b["blk"]:      # runs of one line sit side by side
                continue
            ox = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
            oy = min(a["y1"], b["y1"]) - max(a["y0"], b["y0"])
            if ox > 2 and oy > 2 and ox * oy > 0.15 * min((a["x1"] - a["x0"]) * (a["y1"] - a["y0"]),
                                                          (b["x1"] - b["x0"]) * (b["y1"] - b["y0"])):
                out.append(f"overlap: {a['text']!r} / {b['text']!r}")
    return out


def audit_result(path, page):
    import designs
    import narrative
    import render
    r = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    if r.get("sport") == "volleyball":
        import volley_narrative
        plan = volley_narrative.plan(r, [])
    else:
        plan = narrative.plan(r, [])
    g = designs.game_from(r, plan["cover"])
    found = {}
    for style, _ in designs.STYLES:
        if style in designs.NEEDS_STAR and not g["star"]:
            continue
        slides = render.build_slides(r, g, style)
        todo = enumerate(slides, 1) if style == designs.STYLES[0][0] else [(1, slides[0])]
        for n, body in todo:
            doctype = "<!DOCTYPE html>" if n == 1 else ""
            page.set_content(f"{doctype}<html><head><meta charset=utf-8><style>{designs.CSS}</style></head><body>{body}</body></html>")
            page.wait_for_timeout(80)
            name = f"cover:{style}" if n == 1 else f"slide {n}"
            p = problems(page.evaluate(JS), 1080, 1350)
            if p:
                found[name] = p
    return found


def audit_story(items, page):
    import datetime as dt
    import preview
    import story_timing
    g = items[0]
    now = preview.start_of(g) - story_timing.LEAD
    body = preview.story_html(g, items, now, asof=now)
    page.set_content(f"<html><head><meta charset=utf-8><style>{preview.CSS}body{{height:1920px}}</style></head><body>{body}</body></html>")
    page.wait_for_timeout(80)
    return problems(page.evaluate(JS), 1080, 1920, story=True)


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright
    bad = 0
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        page = b.new_page(viewport={"width": 1080, "height": 1350})
        for path in sys.argv[1:]:
            if path.endswith("upcoming.json") or "upcoming" in path:
                page.set_viewport_size({"width": 1080, "height": 1920})
                res = {"story": audit_story(json.loads(pathlib.Path(path).read_text(encoding="utf-8")), page)}
                page.set_viewport_size({"width": 1080, "height": 1350})
            else:
                res = audit_result(path, page)
            print(f"== {path}")
            for where, ps in res.items():
                for p in ps:
                    if p:
                        bad += 1
                        print(f"  {where}: {p}")
        b.close()
    print(f"{bad} problem(s)")
    sys.exit(1 if bad else 0)
