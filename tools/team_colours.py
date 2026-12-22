"""
Collect each team's real colours from official sources, for choosing the post palettes.
Runs where the league sites are reachable (GitHub Actions: job=teamcolours).

  TPBL  logos linked by the league API (assets.tpbl.basketball/logos/<key>.webp)
  PLG   logos on pleagueofficial.com (matched to the team name printed next to them)
  TPVL  every colour declared on tpvl.tw pages (--*-color CSS variables) + images that name a team
  TVL   logo images on tvl.ctvba.org.tw whose alt/nearby text names a team

The logos are only sampled for colours (k-means over opaque pixels); nothing here is published.
Writes probe/out/team_colours.json and probe/out/team_colours.png (a swatch board).
"""
from __future__ import annotations

import io
import json
import pathlib
import re
import sys

import requests
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "probe" / "out"
OUT.mkdir(parents=True, exist_ok=True)
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
                  "Accept-Language": "zh-TW,zh;q=0.9"})
TPBL = ["mars", "dea", "kings", "leopards", "lioneers", "dreamers", "aquas"]


def palette(img_bytes, k=6):
    """Main colours of a logo: share of opaque pixels per colour cluster, biggest first."""
    im = Image.open(io.BytesIO(img_bytes)).convert("RGBA")
    im.thumbnail((256, 256))
    px = [p[:3] for p in im.getdata() if p[3] > 200]
    if not px:
        return []
    q = Image.new("RGB", (len(px), 1))
    q.putdata(px)
    q = q.quantize(colors=k, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()[:k * 3]
    counts = sorted(q.getcolors(), reverse=True)
    total = sum(c for c, _ in counts)
    return [{"hex": "#%02x%02x%02x" % tuple(pal[i * 3:i * 3 + 3]), "share": round(c / total, 3)}
            for c, i in counts if c / total >= 0.02]


def fetch(url):
    r = S.get(url, timeout=30)
    r.raise_for_status()
    return r


def logos_near_names(html, base, names):
    """{team name: logo url} for <img> tags followed (or labelled) by a team's name."""
    found = {}
    for m in re.finditer(r'<img[^>]+src="([^"]+)"[^>]*>', html):
        src = m.group(1)
        if not re.search(r"logo|team", src, re.I):
            continue
        ctx = m.group(0) + re.sub(r"<[^>]+>", " ", html[m.end():m.end() + 500])
        for n in names:
            if n in ctx and n not in found:
                found[n] = src if src.startswith("http") else ("https:" + src if src.startswith("//") else base + src)
                break
    return found


def main():
    res = {"tpbl": {}, "plg": {}, "tpvl": {}, "tvl": {}, "errors": []}
    for k in TPBL:
        url = f"https://assets.tpbl.basketball/logos/{k}.webp"
        try:
            res["tpbl"][k] = {"logo": url, "palette": palette(fetch(url).content)}
        except Exception as e:  # noqa: BLE001
            res["errors"].append(f"tpbl {k}: {e!r}"[:200])

    try:
        h = fetch("https://pleagueofficial.com/").text
        for n, url in logos_near_names(h, "https://pleagueofficial.com", ["勇士", "領航猿", "方舟", "獵鷹", "鋼鐵人", "國王", "攻城獅", "夢想家"]).items():
            res["plg"][n] = {"logo": url, "palette": palette(fetch(url).content)}
    except Exception as e:  # noqa: BLE001
        res["errors"].append(f"plg: {e!r}"[:200])

    try:
        h = fetch("https://tpvl.tw/").text
        res["tpvl"]["css_colours"] = sorted(set(re.findall(r"(--[\w-]*colou?r[\w-]*):\s*(#[0-9A-Fa-f]{6})", h)))[:80]
        for n, url in logos_near_names(h, "https://tpvl.tw", ["伊斯特", "雲豹", "工程師", "連莊", "天鷹"]).items():
            res["tpvl"][n] = {"logo": url, "palette": palette(fetch(url).content)}
        res["tpvl"]["team_links"] = sorted(set(re.findall(r'href="(/teams?/[^"#?]+)"', h)))[:20]
    except Exception as e:  # noqa: BLE001
        res["errors"].append(f"tpvl: {e!r}"[:200])

    try:
        h = fetch("https://tvl.ctvba.org.tw/").text
        names = ["台電", "臺電", "長力", "國訓", "美津濃", "雲林", "義力", "臺中", "中纖", "鯨華", "高雄", "屏東", "龍邁", "鳳凰", "桑福德", "柯林"]
        for n, url in logos_near_names(h, "https://tvl.ctvba.org.tw", names).items():
            res["tvl"][n] = {"logo": url, "palette": palette(fetch(url).content)}
    except Exception as e:  # noqa: BLE001
        res["errors"].append(f"tvl: {e!r}"[:200])

    (OUT / "team_colours.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    rows = [(f"{lg} {name}", v["palette"]) for lg in ("tpbl", "plg", "tpvl", "tvl")
            for name, v in res[lg].items() if isinstance(v, dict) and v.get("palette")]
    board = Image.new("RGB", (1000, 60 * max(1, len(rows))), "white")
    d = ImageDraw.Draw(board)
    try:
        font = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 22)
    except OSError:
        font = ImageFont.load_default()
    for i, (label, pal) in enumerate(rows):
        d.text((10, i * 60 + 16), label, fill="black", font=font)
        x = 230
        for c in pal:
            w = max(40, int(700 * c["share"]))
            d.rectangle([x, i * 60 + 6, x + w, i * 60 + 54], fill=c["hex"])
            d.text((x + 4, i * 60 + 30), c["hex"], fill="white" if sum(int(c["hex"][j:j + 2], 16) for j in (1, 3, 5)) < 380 else "black", font=font)
            x += w + 4
    board.save(OUT / "team_colours.png")
    print(json.dumps(res, ensure_ascii=False)[:3000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
