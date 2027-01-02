"""
Instagram caption text for result carousels (publish.py posts it).

The first line opens with the league, and the division for 企業排球聯賽 (台電 plays in both).
"""
from __future__ import annotations

HASHTAG_MAX = 5
LEAGUE_NAMES = {"plg": "PLG", "tpvl": "TPVL", "tvl-men": "企業排球聯賽 男子組", "tvl-women": "企業排球聯賽 女子組"}


def opening(r, head):
    league = LEAGUE_NAMES.get(r.get("league"), "TPBL")   # TPBL results carry no "league" key
    return f"{league}｜{head}" if head else league


def loser_records(r):
    """League records set by the losing side. The cover never features them, so the caption has to."""
    win = "away" if r["away_score"] > r["home_score"] else "home"
    return [f"{r[a['side']]['name']}｜{a['sub']}" for a in r.get("angles", [])
            if a["side"] != win and a["kind"].startswith(("record_", "team_record_"))]


def caption_volley(r, plan):
    L = lambda s: r[s]["name"]  # noqa: E731
    head, sub = plan.get("cover", ["", ""])
    lines = [opening(r, head)] + ([sub.replace("\u3000", "\n")] if sub else []) + [""]
    lines.append(f"{L('away')} {r['away_score']} : {r['home_score']} {L('home')}（終場）")
    lines.append("｜".join(f"第{i}局 {p['away_pts']}-{p['home_pts']}" for i, p in enumerate(r["periods"], 1)))
    for side in ("away", "home"):
        box = sorted(r.get("box", {}).get(side, []), key=lambda x: -x["points"])
        if box:
            b = box[0]
            lines.append(f"{L(side)}｜{b['name']} {b['points']}分（攻擊{b['attack']} 攔網{b['block']} 發球{b['ace']}）")
    lines.append(f"{r['date'].replace('-', '/')} {r.get('venue') or ''}".strip())
    lines += ["", "滑看數據對比 →",
              " ".join("#" + t for t in (r.get("hashtags") or ["TPVL", "台灣排球"]) + [L("away").replace(" ", ""), L("home").replace(" ", "")]),
              "（非官方帳號・數據來源：聯盟官網）"]
    return "\n".join(lines)[:2100]


def caption(r, plan):
    if r.get("sport") == "volleyball":
        return caption_volley(r, plan)
    L = lambda s: r[s]["name"]  # noqa: E731
    head, sub = plan.get("cover", ["", ""])
    a, h = r["away_score"], r["home_score"]
    lines = [opening(r, head)]
    if sub:
        lines.append(sub.replace("　", "\n"))
    lines += loser_records(r)
    lines.append("")
    lines.append(f"{L('away')} {a} : {h} {L('home')}（終場）")
    per = "｜".join(f"{p['label'].replace('OT2', '二延').replace('OT', '延長')} {p['away_pts']}-{p['home_pts']}" for p in r["periods"])
    lines.append(per)
    for side in ("away", "home"):
        box = sorted(r.get("box", {}).get(side, []), key=lambda x: -x["pts"])
        if box:
            b = box[0]
            lines.append(f"{L(side)}｜{b['name']} {b['pts']}分 {b['reb']}籃板 {b['ast']}助攻")
    where = r.get("venue") or ""
    if r.get("attendance"):
        where += f"・觀眾 {r['attendance']:,} 人"
    lines.append(f"{r['date'].replace('-', '/')} {where}".strip())
    lines.append("")
    lines.append("滑看各節重點、數據、得分王與戰績 →")
    league = r.get("league_label", "TPBL")
    tags = [league, "台灣籃球", L("away").replace(" ", ""), L("home").replace(" ", "")]
    lines.append(" ".join("#" + t for t in tags[:HASHTAG_MAX]))
    lines.append("（非官方帳號・數據來源：聯盟官網）")
    return "\n".join(lines)[:2100]
