"""
History- and play-by-play-based angles for a finished game.

  facts = game_angles(db, game_id)   # call after history.sync() has stored the game

Each fact: {"kind", "score" (1-10 importance), "head" (cover-headline form), "sub" (subline form),
            "side" (team it is about), "player" (name or None)}
Rules (see the research report): only official games count; "TPBL生涯新高" never plain 生涯新高
(players' earlier PLG/T1/SBL games are not in the data); highs need enough earlier games to mean
something and a minimum value; every number comes from the database.
"""
from __future__ import annotations

import history

TEAM_SHORT = {"lioneers": "攻城獅", "dreamers": "夢想家", "kings": "國王", "dea": "特攻",
              "aquas": "海神", "mars": "戰神", "leopards": "雲豹"}
NUM = "零一二三四五六七八九十"
STAT_ZH = {"pts": ("分", 15), "reb": ("籃板", 10), "ast": ("助攻", 7), "tpm": ("記三分", 4), "stl": ("抄截", 4), "blk": ("火鍋", 4)}
QZH = {"1": "首節", "2": "次節", "3": "第三節", "4": "末節"}


def zh(n):
    return NUM[n] if n <= 10 else (("十" + NUM[n - 10]) if n < 20 else str(n))


def _stat_text(stat, v):
    unit, _ = STAT_ZH[stat]
    return f"{v} 記三分" if stat == "tpm" else f"{v} {unit}" if stat != "pts" else f"{v} 分"


def game_angles(db, game_id):
    g = db.execute("SELECT * FROM games WHERE game_id=?", (game_id,)).fetchone()
    if not g:
        return []
    g = dict(g)
    before, season = g["gamed_at"], g["season_id"]
    sides = {"home": (g["home_id"], g["home_key"], g["home_pts"]), "away": (g["away_id"], g["away_key"], g["away_pts"])}
    win = "home" if g["home_pts"] > g["away_pts"] else "away"
    lose = "away" if win == "home" else "home"
    W, L = TEAM_SHORT.get(sides[win][1], sides[win][1]), TEAM_SHORT.get(sides[lose][1], sides[lose][1])
    facts = []

    # ---- streaks (regular season only; playoffs talk about series instead)
    if g["phase"] == "regular":
        st, n = history.team_streak(db, sides[win][0], before, season)
        if st == "L" and n >= 3:
            facts.append(dict(kind="streak_end", score=9, side=win, player=None,
                              head=f"{W}終止{zh(n)}連敗", sub=f"{W}終止{zh(n)}連敗"))
        elif st == "W" and n >= 2:
            longest = history.team_longest_streak(db, sides[win][0], season, before=before)
            extra = "，本季最長" if n + 1 > longest and n + 1 >= 3 else ""
            facts.append(dict(kind="streak_extend", score=7 if not extra else 8, side=win, player=None,
                              head=f"{W}收下{zh(n + 1)}連勝", sub=f"{W}{zh(n + 1)}連勝{extra}"))
        st, n = history.team_streak(db, sides[lose][0], before, season)
        if st == "W" and n >= 3:
            facts.append(dict(kind="streak_snap", score=8, side=win, player=None,
                              head=f"{W}中斷{L}{zh(n)}連勝", sub=f"{W}中斷{L}{zh(n)}連勝"))
        st, n = history.team_streak(db, sides[lose][0], before, season)
        if st == "L" and n >= 3:
            facts.append(dict(kind="losing_streak", score=4, side=lose, player=None,
                              head=f"{L}吞{zh(n + 1)}連敗", sub=f"{L}吞{zh(n + 1)}連敗"))

    # ---- league records (official games, before this one)
    rec = history.league_records(db, before)
    for side in ("home", "away"):
        tid, key, pts = sides[side]
        T = TEAM_SHORT.get(key, key)
        tg = db.execute("SELECT * FROM team_games WHERE game_id=? AND team_id=?", (game_id, tid)).fetchone()
        r = rec.get("team_pts")
        if r and pts > r["v"]:
            facts.append(dict(kind="team_record_pts", score=10, side=side, player=None,
                              head=f"{T}{pts}分創TPBL紀錄", sub=f"打破 TPBL 單場 {r['v']} 分紀錄"))
        r = rec.get("team_tpm")
        if tg and r and tg["tpm"] > r["v"]:
            facts.append(dict(kind="team_record_tpm", score=10, side=side, player=None,
                              head=f"{T}{tg['tpm']}記三分創紀錄", sub=f"打破 TPBL 單場 {r['v']} 記三分紀錄"))

    # ---- players: league records, TPBL career highs, season highs
    for p in db.execute("SELECT * FROM player_games WHERE game_id=?", (game_id,)):
        p = dict(p)
        side = p["side"]
        b = history.player_bests(db, p["player_id"], before, season)
        best_fact = None
        for stat, (unit, minimum) in STAT_ZH.items():
            v = p[stat]
            if v < minimum:
                continue
            r = rec.get(f"player_{stat}")
            if r and v > r["v"]:
                f = dict(kind=f"record_{stat}", score=10, side=side, player=p["name"],
                         head=f"{p['name']}{_stat_text(stat, v).replace(' ', '')}創紀錄",
                         sub=f"{p['name']} {_stat_text(stat, v)}，打破 TPBL 單場紀錄")
            elif b["games"] >= 10 and v > (b["career"][stat] or 0):
                f = dict(kind=f"career_{stat}", score=8 if stat == "pts" else 7, side=side, player=p["name"],
                         head=f"{p['name']}寫TPBL生涯新高", sub=f"{p['name']} {_stat_text(stat, v)}，TPBL生涯新高")
            elif b.get("season_games", 0) >= 5 and v > (b["season"][stat] or 0):
                f = dict(kind=f"season_{stat}", score=5, side=side, player=p["name"],
                         head=f"{p['name']}本季新高", sub=f"{p['name']} {_stat_text(stat, v)}，本季新高")
            else:
                continue
            f["val"] = v
            if best_fact is None or f["score"] > best_fact["score"]:
                best_fact = f
        if best_fact:
            facts.append(best_fact)

    # ---- game flow from play-by-play
    flow = checked_flow(db, game_id, g)
    if flow:
        d = flow["winner_max_deficit"]
        if d >= 10:
            facts.append(dict(kind="comeback", score=8 if d >= 15 else 7, side=win, player=None,
                              head=f"{W}落後{d}分逆轉", sub=f"{W}一度落後 {d} 分逆轉"))
        if flow["lead_changes"] >= 10:
            facts.append(dict(kind="seesaw", score=6, side=win, player=None,
                              head=f"{flow['lead_changes']}次領先易手", sub=f"全場 {flow['lead_changes']} 次領先易手"))
        # the winner's own best run, even when the loser had a longer one
        # (flows stored before best_run_by_side existed only know the longest run of the game)
        br = flow["best_run_by_side"].get(win) if "best_run_by_side" in flow else flow["best_run"]
        if br and br["side"] == win and br["pts"] >= 12:
            facts.append(dict(kind="run", score=6, side=win, player=None,
                              head=f"{W}打出{br['pts']}比0攻勢", sub=f"{W}一波 {br['pts']}–0 攻勢"))
    return sorted(facts, key=lambda f: (-f["score"], -f.get("val", 0)))


def checked_flow(db, game_id, g=None):
    """Play-by-play facts only if replaying it lands on the official final score."""
    flow = history.game_flow(db, game_id)
    if not flow:
        return None
    g = g or dict(db.execute("SELECT home_pts, away_pts FROM games WHERE game_id=?", (game_id,)).fetchone())
    if list(flow["final"]) != [g["home_pts"], g["away_pts"]]:
        print(f"pbp for {game_id} ends {flow['final']}, box says {g['home_pts']}-{g['away_pts']}: not used")
        return None
    return flow


def quarter_runs(flow):
    """{quarter: (side, pts)} for unanswered runs of 8+ inside a quarter (for quarter slides)."""
    out = {}
    for q, v in (flow or {}).get("best_run_by_quarter", {}).items():
        if v["pts"] >= 8:
            out[q] = (v["side"], v["pts"])
    return out


if __name__ == "__main__":
    import sys, json
    db = history.connect()
    for gid in map(int, sys.argv[1:]):
        print(gid, json.dumps(game_angles(db, gid), ensure_ascii=False, indent=1))
