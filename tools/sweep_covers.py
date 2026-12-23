"""Strict sweep: every cover style x every game in the repo's history (not just today's), through the same
checks as check_visuals (info, size, position, team colour). Exit 1 if anything fails.
    python3 tools/sweep_covers.py [--styles a,b]"""
import json, pathlib, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "render"), str(ROOT / "tools")]


def history_games():
    out = subprocess.run(["git", "log", "--format=%H", "--name-only", "--", "outputs/results/*/data.json"],
                         cwd=ROOT, capture_output=True, text=True).stdout.split("\n")
    seen, games, commit = set(), [], None
    for line in out:
        if len(line) == 40 and " " not in line:
            commit = line
        elif line.strip() and line not in seen:
            r = subprocess.run(["git", "show", f"{commit}:{line}"], cwd=ROOT, capture_output=True, text=True)
            if r.returncode == 0:
                seen.add(line); games.append(json.loads(r.stdout))
    for p in (ROOT / "outputs" / "results").glob("*/data.json"):
        if str(p.relative_to(ROOT)) not in seen:
            games.append(json.loads(p.read_text(encoding="utf-8")))
    return games


def main():
    import os
    import check_visuals as C, designs, narrative, volley_narrative
    from playwright.sync_api import sync_playwright
    only = set(sys.argv[sys.argv.index("--styles") + 1].split(",")) if "--styles" in sys.argv else None
    games, fails, n = history_games(), [], 0
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        page = b.new_page(viewport={"width": 1080, "height": 1350})
        for r in games:
            plan = (volley_narrative if r.get("sport") == "volleyball" else narrative).plan(r, [])
            g = designs.game_from(r, plan["cover"])
            for k, f in designs.STYLES:
                if (only and k not in only) or (k in designs.NEEDS_STAR and not g["star"]):
                    continue
                _, probs, _ = C.check_page(page, f(g), 1, r, g, k)
                n += 1
                fails += [f"{k:12} {r.get('league', 'tpbl'):9} {r['date']} {g['away']['short']}-{g['home']['short']}: {p}" for p in probs]
        b.close()
    print("\n".join(fails))
    print(f"{n} covers checked across {len(games)} games: {len(fails)} problem(s)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
