"""
Volleyball (TPVL) headlines for result carousels. Same contract as narrative.plan():
  plan(r, recent) -> r["_plan"] = {"cover": (head, sub), "periods": [(head, sub, accent_side)], "phrases": [...]}

Periods are sets (labels S1..S5); "totals" are sets won so far. Headlines are words only (the slide
shows the numbers); sublines add what the numbers don't say (match situation, deuce length, who
closed it out, the top scorer). Phrases already used in this post or recent posts are avoided.
"""
from __future__ import annotations

ZH_SET = {"S1": "第一局", "S2": "第二局", "S3": "第三局", "S4": "第四局", "S5": "決勝局"}
NUM = "零一二三四五"


def short(r, side):
    return r[side].get("short") or r[side]["name"]


def other(s):
    return "home" if s == "away" else "away"


def set_kind(w, l, deciding):
    """Classify one set from the winner's and loser's points."""
    target = 15 if deciding else 25
    if w > target:
        return "deuce"                    # went past 25 (or 15): extra points
    if w - l >= 8:
        return "rout"
    if w - l <= 3:
        return "close"
    return "normal"


import hashlib


def _rot(lst, seed):
    """Rotate a candidate list by a per-game seed so different games start from different wordings."""
    if not lst:
        return lst
    k = int(hashlib.md5(str(seed).encode()).hexdigest(), 16) % len(lst)
    return lst[k:] + lst[:k]


POOL = {
    # (kind, situation) -> headline templates; {W} winner short name, {L} loser, {N} set number in Chinese
    "deuce": ["{W}鏖戰拿下第{N}局", "{W}纏鬥中勝出", "{W}關鍵分站穩", "{W}頂住壓力收下此局", "{W}多回合拉鋸後勝出",
              "{W}在 deuce 中笑到最後", "{W}咬下一場硬仗"],
    "rout": ["{W}強勢壓制", "{W}火力全開", "{W}一路領先輕取", "{W}完全掌控節奏", "{W}攻勢如潮", "{W}大比分拿下", "{W}輕鬆收下此局"],
    "close": ["{W}驚險過關", "{W}咬住比分勝出", "{W}關鍵時刻拉開", "{W}小勝一局", "{W}守住最後幾分", "{W}險中求勝"],
    "normal": ["{W}拿下第{N}局", "{W}穩穩收下", "{W}按部就班取分", "{W}掌握主動", "{W}穩住節奏取局", "{W}順利收下第{N}局"],
}
SITUATION = {
    "lead1": ["{W}先馳得點", "{W}開局搶下一局", "{W}首局告捷", "{W}先下一城"],
    "level": ["{W}扳平戰局", "{W}追平局數", "{W}還以顏色", "{W}立刻扳回"],
    "match_point": ["{W}聽牌", "{W}再一局就贏", "{W}握有賽末點", "{W}離勝利剩一局"],
    "sweep": ["{W}直落三橫掃", "{W}三局收工"],
    "win": ["{W}收下勝利", "{W}拿下比賽", "{W}關門成功", "{W}鎖定勝利"],
    "decider_win": ["{W}決勝局勝出", "{W}五局大戰笑到最後", "{W}決勝局咬下勝利", "{W}拚到最後一分"],
    "comeback": ["{W}落後兩局大逆轉", "{W}從0比2逆轉"],
    "pull_back": ["{W}扳回一局", "{W}止血拿下一局"],
}


def plan(r, recent=()):
    recent = set(recent)
    used = set()
    sets = r["periods"]
    n = len(sets)
    W_side = "away" if r["away_score"] > r["home_score"] else "home"
    W, L = short(r, W_side), short(r, other(W_side))
    lost_first_two = n >= 4 and all(s[f"{other(W_side)}_pts"] > s[f"{W_side}_pts"] for s in sets[:2])

    used_tpl = set()

    def pick(cands, **kw):
        cands = _rot(list(cands), r.get("game_id"))
        for avoid_recent in (True, False):
            for c in cands:
                t = c.format(**kw)
                tpl = "T:" + c
                if t in used or tpl in used_tpl:
                    continue
                if avoid_recent and (t in recent or tpl in recent):
                    continue
                used.add(t)
                used_tpl.add(tpl)
                return t
        return cands[0].format(**kw)

    periods = []
    for i, s in enumerate(sets):
        a, h = s["away_pts"], s["home_pts"]
        win = "away" if a > h else "home"
        w, l = max(a, h), min(a, h)
        ws, ls = short(r, win), short(r, other(win))
        deciding = s["label"] == "S5"
        kind = set_kind(w, l, deciding)
        aw, hw = s["away_total"], s["home_total"]
        lead = aw - hw
        last = i == n - 1
        # situation after this set decides the headline family; the set's character goes to the subline
        if last:
            if lost_first_two:
                sit = "comeback"
            elif n == 3:
                sit = "win"          # the cover already says 橫掃
            elif deciding:
                sit = "decider_win"
            else:
                sit = "win"
        elif lead == 0:
            sit = "level"
        elif max(aw, hw) == 2 and (aw > hw) == (win == "away"):
            sit = "match_point"              # the set winner is now one set from the match
        elif max(aw, hw) == 2:
            sit = "pull_back"                # the trailing team won this set
        elif i == 0:
            sit = "lead1"
        else:
            sit = None
        fmt = dict(W=ws, L=ls, N=NUM[i + 1])
        sit_heads = SITUATION.get(sit, []) if sit else []
        head = pick(sit_heads + POOL[kind], **fmt) if sit_heads and kind != "deuce" else pick(POOL[kind] + sit_heads, **fmt)
        # subline: what the numbers on the slide don't say
        parts = []
        if kind == "deuce":
            parts.append("一路纏鬥到 deuce 才分勝負")
        if sit == "pull_back":
            parts.append(f"{ws}扳回一局，比賽繼續")
        elif sit == "match_point":
            parts.append(f"{ws}再拿一局就能收下比賽")
        elif sit == "level" and aw + hw == 4:
            parts.append("戰成 2–2，比賽進入決勝局")
        elif sit == "level":
            parts.append("局數回到同一起跑線")
        elif sit == "lead1" and kind != "deuce":
            parts.append(f"{ws}開局就拉開差距" if kind == "rout" else f"{ws}先取得局數領先")
        elif last and kind != "deuce":
            top = top_scorer(r, win)
            if top:
                parts.append(f"{top['name']} 全場 {top['points']} 分領軍")
        if kind == "close" and not parts:
            parts.append(f"{ls}只差一點就追上")
        sub = "，".join(p for p in parts if p)[:30] or f"{ws}拿下{ZH_SET.get(s['label'], '')}"
        periods.append((head, sub, win))

    # cover
    sw, sl = r[f"{W_side}_score"], r[f"{other(W_side)}_score"]
    fb = (r.get("form_before") or {}).get(other(W_side)) or {}
    snapped = fb.get("streak_type") == "W" and fb.get("streak", 0) >= 3
    first_loss = snapped and fb.get("losses", 0) == 0
    nz = lambda k: "零一二三四五六七八九十"[k] if k <= 10 else str(k)  # noqa: E731
    if snapped:
        cov = [f"{{W}}終結{{L}}{nz(fb['streak'])}連勝", f"{{W}}中斷{{L}}{nz(fb['streak'])}連勝"]
    elif lost_first_two:
        cov = ["{W}落後兩局大逆轉", "{W}絕地反攻", "{W}從0比2逆轉{L}", "{W}連下三局逆轉{L}"]
    elif sw == 3 and sl == 0:
        cov = ["{W}橫掃{L}", "{W}直落三擊退{L}", "{W}三局收拾{L}", "{W}乾淨俐落拿下{L}", "{W}一局未失擊敗{L}", "{W}完封{L}"]
    elif n == 5:
        cov = ["{W}五局大戰勝出", "{W}決勝局擊退{L}", "{W}苦戰五局拿下{L}", "{W}鏖戰五局笑到最後", "{W}決勝局咬下勝利",
               "{W}五局險勝{L}", "{W}拚滿五局奪勝", "{W}熬過五局激戰"]
    else:
        cov = ["{W}擊敗{L}", "{W}四局收下勝利", "{W}四局擊退{L}", "{W}力退{L}", "{W}掉一局仍收勝", "{W}拿下{L}"]
    head = pick(cov, W=W, L=L)
    sub_parts = []
    if first_loss:
        sub_parts.append(f"{L}吞本季首敗")
    top = top_scorer(r, W_side)
    if top:
        sub_parts.append(f"{top['name']} {top['points']} 分")
    f = (r.get("form") or {}).get(W_side) or {}
    if f.get("streak_type") == "W" and f.get("streak", 0) >= 3:
        sub_parts.append(f"{W}{'零一二三四五六七八九十'[f['streak']] if f['streak'] <= 10 else f['streak']}連勝")
    if f:
        sub_parts.append(f"戰績 {f.get('wins', 0)}勝{f.get('losses', 0)}敗")
    r["_plan"] = {"cover": (head, "　".join(sub_parts)), "periods": periods, "phrases": sorted(used | used_tpl)}
    return r["_plan"]


def top_scorer(r, side):
    ps = [p for p in r.get("box", {}).get(side, []) if p.get("points")]
    return max(ps, key=lambda p: p["points"]) if ps else None
