"""
League tables for the last slide of every result post, computed from finished games.

Basketball (TPBL, PLG): wins, losses, win %, games behind, current streak; ordered by win %
then wins. Volleyball (TPVL, TVL): wins, losses and points (3-0 / 3-1 win = 3, 3-2 win = 2,
2-3 loss = 1, as in the TPVL rules), ordered by points then wins.

Each game: {"home": key, "away": key, "home_score": n, "away_score": n, "order": sortable}
Each team: {"key", "name", "color"(optional)}.
"""
from __future__ import annotations


def table(games, teams, volleyball=False):
    rec = {k: {"key": k, "name": t["name"], "color": t.get("color"), "w": 0, "l": 0, "pts": 0, "seq": []}
           for k, t in teams.items()}
    for g in sorted(games, key=lambda g: g["order"]):
        h, a = g["home"], g["away"]
        if h not in rec or a not in rec:
            continue
        hs, as_ = g["home_score"], g["away_score"]
        for side, me, opp in (("home", hs, as_), ("away", as_, hs)):
            t = rec[g[side]]
            won = me > opp
            t["w" if won else "l"] += 1
            t["seq"].append("W" if won else "L")
            if volleyball:
                t["pts"] += (3 if opp <= 1 else 2) if won else (1 if me == 2 else 0)
    rows = list(rec.values())
    for t in rows:
        n = t["w"] + t["l"]
        t["pct"] = t["w"] / n if n else 0.0
        streak = 0
        for x in reversed(t["seq"]):
            if x != t["seq"][-1]:
                break
            streak += 1
        t["streak"] = f"{streak}{'連勝' if t['seq'][-1] == 'W' else '連敗'}" if t["seq"] else "—"
        t["last5"] = t["seq"][-5:]
        del t["seq"]
    if volleyball:
        rows.sort(key=lambda t: (-t["pts"], -t["w"], t["l"]))
    else:
        rows.sort(key=lambda t: (-t["pct"], -t["w"], t["l"]))
        lead = rows[0] if rows else None
        for t in rows:
            t["gb"] = ((lead["w"] - t["w"]) + (t["l"] - lead["l"])) / 2 if lead else 0
    for i, t in enumerate(rows, 1):
        t["rank"] = i
    return rows
