"""
Probe Taiwan league websites for data sources (run on GitHub Actions; the dev workspace can't reach them).

  python probe/probe.py            -> writes probe/out/<name>.* and probe/out/summary.json

For each site: fetch the page, save the first 300 KB, list <script src>, look inside the
first few JS bundles for API-looking URLs, and try known/guessed JSON endpoints.
"""
from __future__ import annotations

import json
import pathlib
import re
import time
from urllib.parse import urljoin

import requests

OUT = pathlib.Path(__file__).parent / "out"
OUT.mkdir(parents=True, exist_ok=True)
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
S.headers["Accept-Language"] = "zh-TW,zh;q=0.9,en;q=0.8"

PAGES = {
    "plg_home": "https://pleagueofficial.com/",
    "plg_schedule": "https://pleagueofficial.com/schedule-regular-season",
    "plg_standings": "https://pleagueofficial.com/standings",
    "tpvl_home": "https://www.tpvl.tw/",
    "tpvl_schedule": "https://www.tpvl.tw/schedule",
    "cpbl_schedule": "https://www.cpbl.com.tw/schedule",
    "cpbl_standings": "https://www.cpbl.com.tw/standings/season",
    "tvl_home": "https://www.ctvba.org.tw/",
    "easl_schedule": "https://easl.basketball/schedule",
    "tpbl_home": "https://tpbl.basketball/",
}
GUESSES = {   # JSON endpoints worth a try (GET)
    "tpvl_api_seasons": "https://api.tpvl.tw/api/seasons",
    "tpvl_api2": "https://www.tpvl.tw/api/seasons",
    "plg_api": "https://pleagueofficial.com/api/schedule",
}
API_RE = re.compile(r"""["'`](https?://[^"'`\s]*?(?:api|graphql|json|data)[^"'`\s]*)["'`]""", re.I)
REL_API_RE = re.compile(r"""["'`](/(?:api|_next/data|wp-json|v\d)/[^"'`\s]{2,120})["'`]""")
summary = {}


def save(name, r):
    ct = r.headers.get("content-type", "")
    ext = "json" if "json" in ct else ("js" if "javascript" in ct else "html")
    (OUT / f"{name}.{ext}").write_bytes(r.content[:300_000])
    return ext


def fetch(name, url, method="GET", **kw):
    try:
        r = S.request(method, url, timeout=25, **kw)
        ext = save(name, r)
        info = {"url": url, "status": r.status_code, "ct": r.headers.get("content-type", ""), "bytes": len(r.content), "file": f"{name}.{ext}"}
    except Exception as e:  # noqa: BLE001
        info, r = {"url": url, "error": repr(e)[:200]}, None
    summary[name] = info
    print(name, json.dumps(info, ensure_ascii=False))
    time.sleep(0.5)
    return r


for name, url in PAGES.items():
    r = fetch(name, url)
    if r is None or r.status_code >= 400 or "html" not in r.headers.get("content-type", ""):
        continue
    html = r.text
    scripts = [urljoin(url, s) for s in re.findall(r'<script[^>]+src="([^"]+)"', html)]
    found = set(API_RE.findall(html)) | {urljoin(url, x) for x in REL_API_RE.findall(html)}
    nd = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    nuxt = "__NUXT__" in html
    for js in [s for s in scripts if not re.search(r"(gtag|googletag|facebook|jquery|analytics|recaptcha)", s)][:8]:
        try:
            t = S.get(js, timeout=25).text
            found |= set(API_RE.findall(t))
            found |= {urljoin(url, x) for x in REL_API_RE.findall(t)}
        except Exception:  # noqa: BLE001
            pass
    summary[name].update(scripts=scripts[:20], api_like=sorted(found)[:80], next_data=bool(nd), nuxt=nuxt,
                         forms=re.findall(r'<form[^>]*action="([^"]*)"', html)[:10],
                         links=sorted(set(re.findall(r'href="(/[^"#?]{2,80})"', html)))[:120])
    if nd:
        (OUT / f"{name}_next.json").write_text(nd.group(1)[:300_000], encoding="utf-8")

for name, url in GUESSES.items():
    fetch(name, url)

# CPBL: the schedule page posts to /schedule/getgamedatas with an anti-forgery token
r = S.get("https://www.cpbl.com.tw/schedule", timeout=25)
tok = re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', r.text)
hdr_tok = re.search(r"RequestVerificationToken['\"]?\s*:\s*['\"]([^'\"]+)", r.text)
summary["cpbl_token"] = {"form": bool(tok), "header": bool(hdr_tok)}
for kind in ("A", "C", "E"):
    data = {"calendar": "2026/10/01", "location": "", "kindCode": kind}
    if tok:
        data["__RequestVerificationToken"] = tok.group(1)
    headers = {"X-Requested-With": "XMLHttpRequest", "Referer": "https://www.cpbl.com.tw/schedule"}
    if hdr_tok:
        headers["RequestVerificationToken"] = hdr_tok.group(1)
    fetch(f"cpbl_getgamedatas_{kind}", "https://www.cpbl.com.tw/schedule/getgamedatas", "POST", data=data, headers=headers)

(OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
