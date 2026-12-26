"""
Cloud entry point (run by GitHub Actions; works locally too).

  python pipeline.py results   # every ~30 min on game nights: new final games -> result carousels
  python pipeline.py stories   # by hand: preview batch (story PNGs + checklist); the daily run uses "site" (calendar files only)

Outputs are committed back to the repo:
  outputs/results/<date>_<game_id>/   carousel PNGs + data.json
  outputs/stories/<batch date>/       story PNGs + checklist.html (open it for the Business Suite session)
  docs/                               GitHub Pages site: calendar files (.ics), team feeds, bio page
  state/                              what has been posted, headline history, layout rotation
"""
import datetime as dt
import json
import os
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tpbl"))
sys.path.insert(0, str(ROOT / "render"))

import tpbl_scraper as tpbl  # noqa: E402
import naming  # noqa: E402
sys.path.insert(0, str(ROOT / "sources"))

STATE = ROOT / "state"
OUT = ROOT / "outputs"
SITE_URL = os.environ.get("SITE_URL", "https://antonio-1110.github.io/tw-sports-feed")


def load(name, default):
    p = STATE / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def save(name, obj):
    STATE.mkdir(exist_ok=True)
    (STATE / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def run_results(lookback_days=None):
    # LOOKBACK_DAYS widens the window for a manual backfill of missed games (default 2 days)
    lookback_days = lookback_days if lookback_days is not None else int(os.environ.get("LOOKBACK_DAYS") or 2)
    import render  # noqa: E402  (imports playwright)
    run_history()  # keep the history database current before writing headlines
    posted = load("posted_results.json", [])
    rotation = load("layout_rotation.json", {"n": 0})
    games = tpbl.season_games()
    today = dt.datetime.now(tpbl.TZ).date()
    new = []
    for g in games:
        d = dt.date.fromisoformat(g["game_date"])
        if g["status"] != "COMPLETED" or g["id"] in posted or (today - d).days > lookback_days:
            continue
        try:
            r = tpbl.fetch_result(g["id"])
        except tpbl.FetchError as e:
            print("skip", g["id"], e)
            continue
        if not r["is_final"]:
            # box score not complete yet (the site updates late) -> try again next run
            print("not final yet", g["id"], [k for k, v in r["checks"].items() if not v])
            continue
        add_history(r, g["id"])
        try:
            r["standings"] = tpbl_standings(g["id"])
        except Exception as e:  # noqa: BLE001
            print("standings failed", e)
        folder = OUT / "results" / naming.result_slug(r)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "data.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        layout = "auto"            # cover style rotates (render.pick_style)
        os.chdir(ROOT / "render")  # headline history lives next to the renderer
        paths = render.render(str(folder / "data.json"), str(folder), layout=layout)
        os.chdir(ROOT)
        rotation["n"] += 1
        posted.append(g["id"])
        new.append((g["id"], layout, len(paths)))
    new += run_plg_results(posted, rotation, today, lookback_days)
    new += run_tpvl_results(posted, today, lookback_days)
    new += run_tvl_results(posted, today, lookback_days)
    prune_outputs()
    write_schedule_cache()
    save("posted_results.json", posted)
    save("layout_rotation.json", rotation)
    hist = ROOT / "render" / "headline_history.json"
    if hist.exists():
        shutil.copy(hist, STATE / "headline_history.json")
    print("new result posts:", new or "none")


def run_plg_results(posted, rotation, today, lookback_days):
    """PLG result carousels, same renderer (PLG ids are stored as "plg-<id>" in posted_results)."""
    import render  # noqa: E402
    sys.path.insert(0, str(ROOT / "sources"))
    import plg, plg_adapter  # noqa: E401,E402
    new = []
    try:
        sched = plg.schedule()
    except Exception as e:  # noqa: BLE001
        print("plg schedule failed", e)
        return new
    for g in sched:
        key = f"plg-{g['id']}"
        if g["status"] != "COMPLETED" or key in posted or (today - dt.date.fromisoformat(g["date"])).days > lookback_days:
            continue
        try:
            res = plg.result(g["id"])
        except Exception as e:  # noqa: BLE001
            print("skip", key, e)
            continue
        if not res["is_final"]:
            print("not final yet", key, res["checks"])
            continue
        r = plg_adapter.to_result(res, g, sched)
        r["standings"] = plg_standings(sched, g)
        folder = OUT / "results" / naming.result_slug(r)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "data.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        layout = "auto"            # cover style rotates (render.pick_style)
        os.chdir(ROOT / "render")
        paths = render.render(str(folder / "data.json"), str(folder), layout=layout)
        os.chdir(ROOT)
        rotation["n"] += 1
        posted.append(key)
        new.append((key, layout, len(paths)))
    return new


def run_tpvl_results(posted, today, lookback_days):
    """TPVL volleyball result carousels (ids stored as "tpvl-<slug>" in posted_results)."""
    import render  # noqa: E402
    sys.path.insert(0, str(ROOT / "sources"))
    import tpvl, tpvl_adapter  # noqa: E401,E402
    new = []
    try:
        sched = tpvl.schedule()
    except Exception as e:  # noqa: BLE001
        print("tpvl schedule failed", e)
        return new
    for m in sched:
        key = f"tpvl-{m['slug']}"
        if m["status"] != "final" or key in posted:
            continue
        if (today - dt.date.fromisoformat(m["start_time"][:10])).days > lookback_days:
            continue
        try:
            res = tpvl.match(m["slug"])
        except Exception as e:  # noqa: BLE001
            print("skip", key, e)
            continue
        r = tpvl_adapter.to_result(res, m, sched)
        r["standings"] = tpvl_standings(sched, m)
        if not r["is_final"]:
            print("not final yet", key, r["checks"])
            continue
        folder = OUT / "results" / naming.result_slug(r)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "data.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        os.chdir(ROOT / "render")
        paths = render.render(str(folder / "data.json"), str(folder))
        os.chdir(ROOT)
        posted.append(key)
        new.append((key, "split", len(paths)))
    return new


def run_tvl_results(posted, today, lookback_days):
    """TVL 企業排球聯賽 (men + women) result carousels; ids stored as "tvl-<gender>-<id>"."""
    import render  # noqa: E402
    sys.path.insert(0, str(ROOT / "sources"))
    import tvl, tvl_adapter  # noqa: E401,E402
    new = []
    try:
        everything = tvl.schedule("all")          # /schedule-mix: men + women in one request
    except Exception as e:  # noqa: BLE001
        print("tvl schedule failed", e)
        return new
    for gender in ("men", "women"):
        sched = [g for g in everything if g["gender"] == gender]
        for g in sched:
            key = f"tvl-{gender}-{g['id']}"
            if g["status"] != "final" or key in posted or (today - dt.date.fromisoformat(g["date"])).days > lookback_days:
                continue
            try:
                res = tvl.match(g["id"], gender)
            except Exception as e:  # noqa: BLE001
                print("skip", key, e)
                continue
            r = tvl_adapter.to_result(res, g, sched)
            r["standings"] = tvl_standings(sched, g, gender)
            if not r["is_final"]:
                print("not final yet", key, r["checks"])
                continue
            folder = OUT / "results" / naming.result_slug(r)
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "data.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
            os.chdir(ROOT / "render")
            paths = render.render(str(folder / "data.json"), str(folder))
            os.chdir(ROOT)
            posted.append(key)
            new.append((key, "split", len(paths)))
    return new


BASKET_NOTE = "依勝率排序（勝率相同以勝場數排列）；官方名次以聯盟公布為準"
VOLLEY_NOTE = "積分：3-0／3-1 勝得 3 分、3-2 勝得 2 分、2-3 敗得 1 分"


def _md(date):
    return f"{int(date[5:7])}/{int(date[8:10])}"


def tpbl_standings(game_id):
    """TPBL regular-season table after game_id, from the history database."""
    import history, standings  # noqa: E401,E402
    db = history.connect()
    g = db.execute("SELECT season_id, gamed_at FROM games WHERE game_id=?", (game_id,)).fetchone()
    if not g:
        return None
    rows = db.execute("""SELECT g.game_id, g.gamed_at, g.home_key, g.away_key, g.home_pts, g.away_pts FROM games g
                         WHERE g.season_id=? AND g.phase='regular' AND g.gamed_at<=?""", (g["season_id"], g["gamed_at"])).fetchall()
    import render  # noqa: E402
    teams = {k: {"name": v[0]} for k, v in render.TEAM_STYLE.items() if k in {r_["home_key"] for r_ in rows} | {r_["away_key"] for r_ in rows}}
    games = [{"home": x["home_key"], "away": x["away_key"], "home_score": x["home_pts"], "away_score": x["away_pts"],
              "order": (x["gamed_at"], x["game_id"])} for x in rows]
    return {"title": "TPBL 戰績", "asof": _md(g["gamed_at"][:10]), "rows": standings.table(games, teams), "note": BASKET_NOTE}


def plg_standings(sched, upto):
    import plg_adapter, standings  # noqa: E401,E402
    key = {k: v[0] for k, v in plg_adapter.TEAMS.items()}
    done = [g for g in sched if g["status"] == "COMPLETED" and g.get("phase", "regular") == "regular"
            and (g["date"], g["id"]) <= (upto["date"], upto["id"])]
    teams = {key[n]: {"name": n} for n in {g["home"] for g in sched} | {g["away"] for g in sched} if n in key}
    games = [{"home": key.get(g["home"]), "away": key.get(g["away"]), "home_score": g["home_score"], "away_score": g["away_score"],
              "order": (g["date"], g["id"])} for g in done]
    return {"title": "PLG 戰績", "asof": _md(upto["date"]), "rows": standings.table(games, teams), "note": BASKET_NOTE}


def tpvl_standings(sched, upto):
    import tpvl_adapter, standings  # noqa: E401,E402
    T = tpvl_adapter.TEAMS
    done = [m for m in sched if m["status"] == "final" and m["start_time"] <= upto["start_time"]]
    teams = {T[s_][0]: {"name": T[s_][1]} for s_ in {m["home"] for m in sched} | {m["away"] for m in sched} if s_ in T}
    games = [{"home": T[m["home"]][0], "away": T[m["away"]][0], "home_score": m["home_sets"], "away_score": m["away_sets"],
              "order": m["start_time"]} for m in done if m["home"] in T and m["away"] in T]
    return {"title": "TPVL 戰績", "asof": _md(upto["start_time"][:10]), "rows": standings.table(games, teams, volleyball=True),
            "note": VOLLEY_NOTE}


def tvl_standings(sched, upto, gender):
    import tvl_adapter, standings  # noqa: E401,E402
    T = tvl_adapter.TEAMS
    done = [g for g in sched if g["status"] == "final" and (g["date"], g["time"] or "", g["id"]) <= (upto["date"], upto["time"] or "", upto["id"])]
    teams = {}
    for g in sched:
        for side in ("home", "away"):
            if g[side] in T:
                teams[T[g[side]][0]] = {"name": T[g[side]][1], "color": g.get(f"{side}_color")}
    games = [{"home": T[g["home"]][0], "away": T[g["away"]][0], "home_score": g["home_sets"], "away_score": g["away_sets"],
              "order": (g["date"], g["time"] or "", g["id"])} for g in done if g["home"] in T and g["away"] in T]
    return {"title": f"企業聯賽{'男' if gender == 'men' else '女'}子組 戰績", "asof": _md(upto["date"]),
            "rows": standings.table(games, teams, volleyball=True), "note": VOLLEY_NOTE}


def add_history(r, game_id):
    """Attach history/play-by-play facts (records, TPBL career highs, streaks, runs) to a result."""
    import history, angles  # noqa: E401,E402
    db = history.connect()
    if not db.execute("SELECT 1 FROM games WHERE game_id=?", (game_id,)).fetchone():
        history.sync(db)   # finished after this run's first sync
    r["angles"] = angles.game_angles(db, game_id)
    flow = angles.checked_flow(db, game_id)
    r["quarter_runs"] = angles.quarter_runs(flow)
    if flow and "swings_by_quarter" in flow:
        r["quarter_swings"] = flow["swings_by_quarter"]
    print("angles", game_id, [a["head"] for a in r["angles"]][:4])


def run_history(full=False):
    import history, pbp  # noqa: E401,E402
    if full and history.DB_PATH.exists():
        history.DB_PATH.unlink()   # full rebuild from scratch
    db = history.connect()
    n = history.sync(db, full=full)
    tot = db.execute("SELECT COUNT(*) FROM games").fetchone()[0]
    fl = db.execute("SELECT COUNT(*) FROM game_flow WHERE json IS NOT NULL").fetchone()[0]
    print(f"history: +{n} games, {tot} total, {fl} with play-by-play")
    for r in db.execute("SELECT season_id, phase, COUNT(*) c FROM games GROUP BY 1,2 ORDER BY 1,2"):
        print("  ", dict(r))
    # self-check against numbers computed independently in the browser for game 27561
    ref = {"final": [110, 107], "lead_changes": 14, "ties": 9, "largest_lead": {"home": 13, "away": 7},
           "best_run": {"side": "home", "pts": 9}}
    got = history.game_flow(db, 27561)
    if got:
        ok = (list(got["final"]) == ref["final"] and got["lead_changes"] == ref["lead_changes"] and got["ties"] == ref["ties"]
              and got["largest_lead"] == ref["largest_lead"] and got["best_run"]["side"] == "home" and got["best_run"]["pts"] == 9)
        print("pbp self-check 27561:", "OK" if ok else f"MISMATCH {got}")
    print("records:", history.league_records(db, "9999"))
    return db


def run_archive():
    """Bring the PLG and volleyball (TPVL + TVL) history databases up to date (daily). TPBL's is updated by
    every results run (run_history). One league's site being down must not stop the others."""
    import plg_history, volley_history  # noqa: E401,E402
    for name, job in (("plg", plg_history.sync), ("volley", volley_history.sync)):
        try:
            job()
        except Exception as e:  # noqa: BLE001
            print(f"archive: {name} failed: {e!r}")


KEEP_DAYS = 7   # result folders and story batches older than this are deleted (they stay in git history)


def prune_outputs(keep_days=KEEP_DAYS):
    """Keep only recent outputs in the repo; anything older than keep_days is removed."""
    import re
    import shutil
    cutoff = dt.date.today() - dt.timedelta(days=keep_days)
    removed = []
    for f in (OUT / "results").glob("*"):
        m = re.search(r"-(\d{8})-", f.name)
        if f.is_dir() and m and dt.datetime.strptime(m.group(1), "%Y%m%d").date() < cutoff:
            shutil.rmtree(f)
            removed.append(f.name)
    for f in (OUT / "stories").glob("*"):
        if f.is_dir() and re.fullmatch(r"\d{4}-\d{2}-\d{2}", f.name) and dt.date.fromisoformat(f.name) < cutoff:
            shutil.rmtree(f)
            removed.append(f"stories/{f.name}")
    for f in (OUT / "stories" / "live").glob("*"):
        if f.is_dir() and re.fullmatch(r"\d{4}-\d{2}-\d{2}", f.name) and dt.date.fromisoformat(f.name) < cutoff:
            shutil.rmtree(f)
            removed.append(f"stories/live/{f.name}")
    if removed:
        print("pruned", removed)


def write_schedule_cache():
    """Tip-off times of recent and upcoming games for gate.py (decides when results runs are needed)."""
    now = dt.datetime.now(tpbl.TZ).replace(tzinfo=None)
    keep = lambda start: start >= now - dt.timedelta(days=3)  # noqa: E731
    cache = []
    try:
        for g in tpbl.season_games():
            start = dt.datetime.fromisoformat(g["gamed_at"])
            if keep(start):
                cache.append({"key": str(g["id"]), "id": g["id"], "league": "tpbl", "start": start.isoformat(timespec="minutes")})
    except Exception as e:  # noqa: BLE001
        print("tpbl schedule for cache failed", e)
    try:
        sys.path.insert(0, str(ROOT / "sources"))
        import plg  # noqa: E402
        for g in plg.schedule():
            start = dt.datetime.fromisoformat(f"{g['date']}T{g['time']}")
            if keep(start):
                cache.append({"key": f"plg-{g['id']}", "id": g["id"], "league": "plg", "start": start.isoformat(timespec="minutes")})
    except Exception as e:  # noqa: BLE001
        print("plg schedule for cache failed", e)
    try:
        import tpvl  # noqa: E402
        for m in tpvl.schedule():
            start = dt.datetime.fromisoformat(m["start_time"])
            if keep(start):
                cache.append({"key": f"tpvl-{m['slug']}", "id": m["slug"], "league": "tpvl", "start": start.isoformat(timespec="minutes")})
    except Exception as e:  # noqa: BLE001
        print("tpvl schedule for cache failed", e)
    try:
        import tvl  # noqa: E402
        for g in tvl.schedule("all"):
            if not g["time"]:
                continue
            start = dt.datetime.fromisoformat(f"{g['date']}T{g['time']}")
            if keep(start):
                cache.append({"key": f"tvl-{g['gender']}-{g['id']}", "id": g["id"], "league": "tvl", "start": start.isoformat(timespec="minutes")})
    except Exception as e:  # noqa: BLE001
        print("tvl schedule for cache failed", e)
    if cache:
        save("schedule_cache.json", sorted(cache, key=lambda x: x["start"]))
        print("schedule cache:", len(cache), "games")


def run_stories(days=8, render=True):
    """Calendar files, game pages and bio page for the next `days` days, published to docs/.
    render=True also writes the preview batch (story PNGs + checklist.html) into outputs/stories/<date>/;
    the daily run uses render=False ("site" job): the live stories are rendered and posted by storypub."""
    import preview  # noqa: E402
    now = dt.datetime.now(tpbl.TZ).replace(tzinfo=None)
    write_schedule_cache()
    prune_outputs()
    items = tpbl.preview_items(days)
    batch = OUT / "stories" / now.strftime("%Y-%m-%d")
    batch.mkdir(parents=True, exist_ok=True)
    (batch / "upcoming.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    plan = preview.build(str(batch / "upcoming.json"), str(batch), SITE_URL, data_time=now, stories=render)
    # publish calendar files + bio page to GitHub Pages (docs/)
    site = ROOT / "docs"
    import calendar_links as cal  # noqa: E402
    # season subscription feeds (docs/teams/*.ics, docs/league.ics) cover every remaining game
    cal.write_outputs(tpbl.upcoming(days=300), str(site), SITE_URL)
    for sub in ("games", "teams", "g"):
        (site / sub).mkdir(parents=True, exist_ok=True)
        for f in list((batch / "site" / sub).glob("*.ics")) + list((batch / "site" / sub).glob("*.html")):
            shutil.copy(f, site / sub / f.name)   # keep older game files so links never break
    for f in ("index.html",):
        if (batch / "site" / f).exists():
            shutil.copy(batch / "site" / f, site / f)
    (site / ".nojekyll").touch()
    shutil.rmtree(batch / "site", ignore_errors=True)
    if not render:
        shutil.rmtree(batch, ignore_errors=True)   # only the site files were wanted
    for g, post, note in plan:
        print(g["game_id"], g["date"], g["time"], note or f"post {post:%m/%d %H:%M}")


def run_storypub():
    """Render the upcoming-game stories that are due now (story_timing.LEAD, 23 h, before tip-off) from
    fresh data, for every league in story_timing.STORY_LEAGUES (TPBL, PLG, TPVL).
    They are listed in state/stories_due.json; publish.py stories posts them after the commit."""
    import preview  # noqa: E402
    now = dt.datetime.now(tpbl.TZ).replace(tzinfo=None)
    pub_p = STATE / "published_stories.json"
    published = json.loads(pub_p.read_text()) if pub_p.exists() else []
    items = []
    try:
        items += tpbl.preview_items(2)
    except Exception as e:  # noqa: BLE001
        print("tpbl story data failed:", e)
    try:
        sys.path.insert(0, str(ROOT / "sources"))
        import plg, plg_adapter  # noqa: E401,E402
        items += plg_adapter.preview_items(plg.schedule(), now, 2)
    except Exception as e:  # noqa: BLE001
        print("plg story data failed:", e)
    try:
        import tpvl, tpvl_adapter  # noqa: E401,E402

        def venue(slug):   # the league's own venue name, fetched only for stories not yet published
            return None if f"tpvl-{slug}" in published else tpvl.match(slug).get("venue_name")
        items += tpvl_adapter.preview_items(tpvl.schedule(), now, 2, venue_name=venue)
    except Exception as e:  # noqa: BLE001
        print("tpvl story data failed:", e)
    out = OUT / "stories" / "live" / now.strftime("%Y-%m-%d")
    done, held = preview.render_live(items, now, out, published)
    for g, note in held:
        print("story held:", g["game_id"], note)
    due_p = STATE / "stories_due.json"
    due = json.loads(due_p.read_text()) if due_p.exists() else []
    due = [d for d in due if d["key"] not in {str(g["game_id"]) for g, _ in done}]   # a retry posts the fresh render
    for g, path in done:
        print("story ready:", g["game_id"], path.relative_to(ROOT))
        due.append({"key": str(g["game_id"]), "path": path.relative_to(ROOT).as_posix(),
                    "tipoff": f"{g['date']}T{g['time']}"})
    save("stories_due.json", due)


def run_leagues():
    """Pull schedules and the latest finished games for the other Taiwan leagues (PLG, TPVL)."""
    sys.path.insert(0, str(ROOT / "sources"))
    import plg, tpvl  # noqa: E401,E402
    out = ROOT / "data" / "leagues"
    out.mkdir(parents=True, exist_ok=True)
    report = {}
    try:
        games = plg.schedule()
        (out / "plg_schedule.json").write_text(json.dumps(games, ensure_ascii=False, indent=1), encoding="utf-8")
        done = [g for g in games if g["status"] == "COMPLETED"]
        report["plg"] = {"games": len(games), "completed": len(done)}
        for g in done[-2:]:
            r = plg.result(g["id"])
            r["schedule"] = g
            r["pbp_rows"] = plg.pbp(g["id"])
            (out / f"plg_game_{g['id']}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
            report["plg"][g["id"]] = {"final": r["is_final"], "checks": r["checks"], "pbp_rows": len(r["pbp_rows"]),
                                      "score": f"{g['away']} {r['away_score']}-{r['home_score']} {g['home']}"}
    except Exception as e:  # noqa: BLE001
        report["plg_error"] = repr(e)[:300]
    try:
        ms = tpvl.schedule()
        (out / "tpvl_schedule.json").write_text(json.dumps(ms, ensure_ascii=False, indent=1), encoding="utf-8")
        fin = [m for m in ms if m["status"] == "final"]
        report["tpvl"] = {"matches": len(ms), "final": len(fin)}
        for m in fin[-2:]:
            r = tpvl.match(m["slug"])
            r["schedule"] = m
            (out / f"tpvl_{m['slug']}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
            report["tpvl"][m["slug"]] = {"sets": r["sets"], "final": r["is_final"],
                                         "players": {k: len(v) for k, v in r["players"].items()}}
    except Exception as e:  # noqa: BLE001
        report["tpvl_error"] = repr(e)[:300]
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    # restore headline history so phrasing variety carries across runs
    if (STATE / "headline_history.json").exists():
        shutil.copy(STATE / "headline_history.json", ROOT / "render" / "headline_history.json")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "results"
    {"results": run_results, "stories": run_stories, "site": lambda: run_stories(render=False), "storypub": run_storypub,
     "history": lambda: run_history(full=True), "leagues": run_leagues, "igcheck": lambda: None, "cache": write_schedule_cache, "archive": run_archive, "prune": prune_outputs, "plghistory": lambda: __import__("plg_history").sync(full=True)}[cmd]()
