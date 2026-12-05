"""Fetch every URL in probe/targets.txt ("name url [POST k=v&k=v]") into probe/out/ (full bodies)."""
import json, pathlib, time, requests
D = pathlib.Path(__file__).parent; OUT = D / "out"; OUT.mkdir(exist_ok=True)
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
                  "Accept-Language": "zh-TW,zh;q=0.9"})
log = {}
for line in (D / "targets.txt").read_text().splitlines():
    if not line.strip() or line.startswith("#"):
        continue
    parts = line.split()
    name, url = parts[0], parts[1]
    try:
        if len(parts) > 2 and parts[2] == "POST":
            data = dict(x.split("=", 1) for x in parts[3].split("&")) if len(parts) > 3 else {}
            r = S.post(url, data=data, timeout=30, headers={"X-Requested-With": "XMLHttpRequest"})
        else:
            r = S.get(url, timeout=30)
        ct = r.headers.get("content-type", "")
        ext = "json" if "json" in ct else "js" if "javascript" in ct else "webp" if "webp" in ct else "jpg" if "jpeg" in ct else "png" if "image" in ct else "html"
        (OUT / f"{name}.{ext}").write_bytes(r.content[:5_000_000])
        log[name] = {"url": url, "status": r.status_code, "ct": ct, "bytes": len(r.content)}
    except Exception as e:
        log[name] = {"url": url, "error": repr(e)[:200]}
    print(name, log[name]); time.sleep(0.4)
(OUT / "fetch_log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
