"""
Traditional Chinese headlines for result carousels, built from the scraper's JSON.

Every headline is chosen by rules from the numbers (who led, by how much, whether
the lead changed, streaks), so the wording always matches what happened.
Later an LLM can rewrite these for variety, but it should only rephrase, never
add facts.
"""
TEAM_SHORT = {
    "lioneers": "攻城獅", "dreamers": "夢想家", "kings": "國王", "dea": "特攻",
    "aquas": "海神", "mars": "戰神", "leopards": "雲豹",
    "braves": "勇士", "pilots": "領航猿", "ghosthawks": "獵鷹", "ark": "方舟",
}
NUM = "零一二三四五六七八九十"


def zh_num(n: int) -> str:
    if n <= 10:
        return NUM[n]
    if n < 20:
        return "十" + (NUM[n - 10] if n > 10 else "")
    return str(n)


def short(r, side):
    return TEAM_SHORT.get(r[side]["key"], r[side]["name"])


ZH_PERIOD = {"Q1": "首節", "Q2": "次節", "Q3": "第三節", "Q4": "末節",
             "S1": "第一局", "S2": "第二局", "S3": "第三局", "S4": "第四局", "S5": "決勝局"}


def zh_period(label):
    if label == "OT":
        return "延長賽"
    if label.startswith("OT"):
        return "第" + zh_num(int(label[2:])) + "延長"
    return ZH_PERIOD.get(label, label)


def other(side):
    return "away" if side == "home" else "home"


def period_lead(p):
    """(leading side or None, margin) at the end of this period."""
    d = p["away_total"] - p["home_total"]
    return ("away" if d > 0 else "home" if d < 0 else None), abs(d)


def _star(r, p):
    """Top scorer of the period across both teams: (team short name, side, player) or None."""
    best = None
    for side in ("away", "home"):
        for t in p["top_scorers"][side][:1]:
            if best is None or t["pts"] > best[2]["pts"]:
                best = (short(r, side), side, t)
    return best


def _ma(x):
    try:
        m, a = map(int, str(x).split("/"))
        return m, a
    except ValueError:
        return 0, 0


def _end_label(r, k):
    lab = r["periods"][k]["label"]
    return "半場" if lab == "Q2" else f"{zh_period(lab)}結束"


# ------------------------------------------------------------------ "why" insights
def stat_insights(r, i, side):
    """Notable team stats for one period that explain it (numbers NOT already on the slide).
    Returns [(kind, subline_text, score, headline_text)] best first."""
    p = r["periods"][i]
    st = (p.get("stats") or {})
    X, Y = st.get(side) or {}, st.get(other(side)) or {}
    if not X:
        return []
    xn, yn = short(r, side), short(r, other(side))
    out = []
    run = (r.get("quarter_runs") or {}).get(str(i + 1))
    if run and run[0] == side:
        out.append(("run", f"{xn}打出一波 {run[1]}–0 攻勢", run[1] * 3, f"{xn}{zh_num(run[1]) if run[1] <= 20 else run[1]}比零猛攻"))
    fm, fa = _ma(X.get("field_goals"))
    if fa >= 10 and fm / fa >= 0.55:
        out.append(("fg_hot", f"{xn}投籃 {fm}/{fa}，命中率 {round(100 * fm / fa)}%", 100 * fm / fa - 50, f"{xn}手感發燙"))
    tm, ta = _ma(X.get("three_pointers"))
    if tm >= 3 and tm / ta >= 0.5:
        out.append(("three_hot", f"{xn}三分球 {tm}/{ta} 開火", tm * 4, f"{xn}外線開火"))
    om, oa = _ma(Y.get("field_goals"))
    if oa >= 12 and om / oa <= 0.34:
        out.append(("opp_cold", f"{yn}只投進 {om}/{oa}", (40 - 100 * om / oa), f"{yn}手感冰冷"))
    if (Y.get("turnovers") or 0) >= 5:
        out.append(("opp_tov", f"{yn}出現 {Y['turnovers']} 次失誤", Y["turnovers"] * 3, f"{yn}{zh_num(Y['turnovers'])}次失誤送分"))
    if (X.get("steals") or 0) >= 4:
        out.append(("steals", f"{xn}抄截 {X['steals']} 次", X["steals"] * 3, f"{xn}抄截{zh_num(X['steals'])}次"))
    if (X.get("fast_break_points") or 0) >= 8:
        out.append(("fastbreak", f"{xn}快攻拿下 {X['fast_break_points']} 分", X["fast_break_points"], f"{xn}快攻得手"))
    if (X.get("points_in_paint") or 0) >= 16:
        out.append(("paint", f"{xn}禁區得到 {X['points_in_paint']} 分", X["points_in_paint"] - 8, f"{xn}禁區稱霸"))
    if (X.get("second_chance_points") or 0) >= 7:
        out.append(("second", f"{xn}二波進攻得 {X['second_chance_points']} 分", X["second_chance_points"], f"{xn}二波進攻建功"))
    fm2, fa2 = _ma(X.get("free_throws"))
    if fm2 >= 8:
        out.append(("ft", f"{xn}罰球 {fm2}/{fa2}", fm2, f"{xn}罰球線穩定得分"))
    return sorted(out, key=lambda x: -x[2])


def player_insights(r, i, accent):
    """Individual lines worth mentioning for period i, from both teams (accent team favoured).
    Returns [(kind, subline_text, score, player_name or None, headline_text, side)], one per player."""
    p = r["periods"][i]
    players = p.get("players") or {}
    shown = {t["name"] for s in ("away", "home") for t in p["top_scorers"][s][:1]}  # already on the slide
    out = []
    for side in ("away", "home"):
        ps = players.get(side) or []
        team = short(r, side)
        bonus = 6 if side == accent else 0
        tens = [x for x in ps if x["pts"] >= 10]
        if len(tens) >= 2:
            out.append(("multi10", f"{team}{zh_num(len(tens))}人單節得分上雙", 30 + bonus, None,
                        f"{team}雙槍齊發" if len(tens) == 2 else f"{team}{zh_num(len(tens))}人得分上雙", side))
        scorers = [x for x in ps if x["pts"] > 0]
        if len(scorers) >= 6:
            out.append(("spread", f"{team}單節{zh_num(len(scorers))}人得分", 12 + bonus, None, f"{team}多點開花", side))
        for x in ps:
            tm, ta = _ma(x.get("three"))
            fm, fa = _ma(x.get("fg"))
            nm = x["name"]
            cands = []
            if tm >= 2:
                if tm == ta:
                    cands.append(("threes", f"{nm}三分 {ta} 投 {tm} 中", tm * 6 + 4, f"{nm}三分彈無虛發"))
                else:
                    cands.append(("threes", f"{nm}單節 {tm} 記三分", tm * 6, f"{nm}外線{zh_num(tm)}響"))
            if fm >= 4 and fm / fa >= 0.75:
                cands.append(("eff", f"{nm}出手 {fa} 次命中 {fm} 球", fm * 4, f"{nm}彈無虛發" if fm == fa else f"{nm}出手精準"))
            if x["pts"] >= 8 and nm not in shown:
                cands.append(("second", f"{nm}也拿下 {x['pts']} 分", x["pts"], f"{nm}挺身而出"))
            if x["reb"] >= 5:
                cands.append(("reb", f"{nm}單節 {x['reb']} 籃板", x["reb"] * 2.5, f"{nm}籃板稱霸"))
            if x["ast"] >= 4:
                cands.append(("ast", f"{nm}送出 {x['ast']} 助攻", x["ast"] * 3, f"{nm}串聯攻勢"))
            if x["stl"] >= 2:
                cands.append(("stl", f"{nm}抄截 {x['stl']} 次", x["stl"] * 5, f"{nm}抄截建功"))
            if x["blk"] >= 2:
                cands.append(("blk", f"{nm}送出 {x['blk']} 次火鍋", x["blk"] * 6, f"{nm}禁區封阻"))
            if cands:
                k, txt, sc, hd = max(cands, key=lambda c: c[2])
                out.append((k, txt, sc + bonus, nm, hd, side))
    return sorted(out, key=lambda x: -x[2])


def game_context(r, side, upto):
    """Whole-game facts about `side` up to period index `upto` (exclusive), as
    [(kind, text)]: the deficit it came back from, or the lead it let slip."""
    out = []
    opp = other(side)
    worst = (0, None)  # biggest deficit at a period end, latest one if tied
    best = (0, None)
    for k in range(upto):
        p = r["periods"][k]
        diff = p[f"{side}_total"] - p[f"{opp}_total"]
        if -diff >= worst[0]:
            worst = (-diff, k)
        if diff >= best[0]:
            best = (diff, k)
    if worst[0] >= 8:
        out.append(("deficit", f"{_end_label(r, worst[1])}還落後 {worst[0]} 分"))
    if best[0] >= 10:
        out.append(("lead", f"{_end_label(r, best[1])}領先多達 {best[0]} 分"))
    return out


def streak_text(r, side):
    f = (r.get("form") or {}).get(side)
    if f and f["streak"] >= 2:
        return f"{'吞' if f['streak_type'] == 'L' else '豪取'}{zh_num(f['streak'])}連{'敗' if f['streak_type'] == 'L' else '勝'}"
    return ""


# ---------------------------------------------------------------- headlines (words only)
BACK_AND_FORTH = {"open_close", "tight3", "tight4"}   # 首節互有來回 / 戰況膠著 / 雙方拉鋸


def period_candidates(r, i):
    """Headline candidates; 'back-and-forth' wording only when play-by-play shows the lead
    actually changing hands or the score being tied at least twice in that quarter."""
    c = _period_candidates(r, i)
    sw = r.get("quarter_swings")
    if sw is not None and sw.get(str(i + 1), 0) < 2:
        c = [x for x in c if x[0] not in BACK_AND_FORTH] or c
    return c


def _period_candidates(r, i):
    """Headlines that truthfully describe period i, best first, as
    (template_id, headline, accent_side, context_kind_wanted). No numbers that the slide
    already shows; the subline is filled in by plan()."""
    p = r["periods"][i]
    last = i == len(r["periods"]) - 1
    ap, hp = p["away_pts"], p["home_pts"]
    q_win = "away" if ap > hp else "home" if hp > ap else None
    lead, m = period_lead(p)
    prev_lead, prev_m = period_lead(r["periods"][i - 1]) if i else (None, 0)
    name = lambda s: short(r, s)
    zp = zh_period(p["label"])
    star = _star(r, p)
    c = []

    if last:
        g_win = "away" if r["away_score"] > r["home_score"] else "home"
        g_lose = other(g_win)
        W, L = name(g_win), name(g_lose)
        margin = abs(r["away_score"] - r["home_score"])
        if prev_lead is None and i > 0:
            c += [("final_tied_win", f"{W}{zp}勝出", g_win, "deficit"), ("final_tied_win2", f"{W}{zp}笑到最後", g_win, "deficit")]
        elif margin >= 15 and prev_lead == g_win:
            c += [("final_cruise", f"{W}{zp}輕鬆收尾", g_win, "lead"), ("final_cruise2", f"{W}一路領先到底", g_win, "lead"),
                  ("final_cruise3", f"{W}大勝收工", g_win, "lead")]
        elif prev_lead == g_lose:
            c += [("final_comeback", f"{W}{zp}逆轉！", g_win, "deficit"), ("final_comeback2", f"{W}完成大逆轉", g_win, "deficit"),
                  ("final_comeback3", f"{W}{zp}翻盤", g_win, "deficit")]
        elif q_win == g_lose:
            c += [("final_rally_short", f"{L}反撲未果", g_lose, "deficit"), ("final_rally_short2", f"{L}追分功虧一簣", g_lose, "deficit"),
                  ("final_rally_short3", f"{W}頂住{L}追擊", g_win, "lead")]
        elif margin <= 3:
            c += [("final_hold_close", f"{W}驚險守住", g_win, "lead"), ("final_hold_close2", f"{W}守住最後一擊", g_win, "lead")]
        else:
            c += [("final_hold", f"{W}{zp}穩住勝局", g_win, "lead"), ("final_hold2", f"{W}{zp}關門", g_win, "lead")]
        if star and star[2]["pts"] >= 10:
            c.append(("final_star", f"{star[2]['name']}{zp}扛起{star[0]}", star[1], None))
        return c

    if lead is None:
        nxt = zh_period(r["periods"][i + 1]["label"])
        if p["label"] == "Q4" or p["label"].startswith("OT"):
            if q_win and prev_lead and prev_lead != q_win:
                c += [("tie_force_ot", f"{name(q_win)}追平 逼進{nxt}", q_win, None), ("tie_force_ot2", f"{name(q_win)}扳平 拖入{nxt}", q_win, None)]
            again = "再度" if p["label"].startswith("OT") else ""
            c += [("tie_to_ot", f"{again}戰平 進入{nxt}", q_win or "away", None), ("tie_to_ot2", f"比賽{again}進入{nxt}", q_win or "away", None)]
            return c
        c += [("tie_score", f"{_end_label(r, i)}戰成平手", q_win or "away", None), ("tie_even", f"{zp}平分秋色", q_win or "away", None)]
        if star and star[2]["pts"] >= 8:
            c.append(("tie_star", f"{star[2]['name']}{zp}發威", star[1], None))
        return c

    L = name(lead)
    if i == 0:
        if m >= 8:
            c += [("open_strong", f"{L}開局強勢", lead, None), ("open_strong2", f"{L}一開賽就壓制", lead, None),
                  ("open_strong3", f"{L}開局就拉開", lead, None)]
        else:
            c += [("open_close", "首節互有來回", lead, None), ("open_close2", f"{L}首節小幅領先", lead, None),
                  ("open_close3", "開局比分緊咬", lead, None)]
    elif prev_lead and prev_lead != lead:
        c += [("flip", f"{L}逆轉超前", lead, None), ("flip2", f"{L}{zp}反超", lead, None), ("flip3", f"{zp}風向改變", lead, None)]
    elif q_win == lead and m - prev_m >= 6:
        c += [("extend", f"{L}{zp}拉開差距", lead, None), ("extend2", f"{L}{zp}火力全開", lead, None),
              ("extend3", f"{L}持續擴大領先", lead, None)]
    elif q_win and q_win != lead and prev_m - m >= 5:
        c += [("cut", f"{name(q_win)}追分", q_win, None), ("cut2", f"{name(q_win)}{zp}追近", q_win, None),
              ("cut3", f"{name(q_win)}咬住比分", q_win, None)]
    elif m <= 6:
        c += [("tight", f"{zp}比分緊咬", lead, None), ("tight2", f"{L}保持些微領先", lead, None),
              ("tight3", f"{zp}戰況膠著", lead, None), ("tight4", f"{zp}雙方拉鋸", lead, None)]
        if q_win:
            c.insert(1, ("tight_qwin", f"{name(q_win)}{zp}稍占上風", q_win, None))
    else:
        c += [("hold_lead", f"{L}守住領先", lead, None),
              ("hold_lead2", f"{L}穩住{'兩位數' if m >= 10 else ''}領先", lead, None)]
        if q_win and q_win != lead:
            c.insert(1, ("hold_qwin", f"{name(q_win)}{zp}稍占上風", q_win, None))
        if abs(ap - hp) <= 3:
            c.append(("hold_even", f"{zp}互有攻守", lead, None))
    if star and star[2]["pts"] >= 8:
        c.append(("star", f"{star[2]['name']}{zp}發威", star[1], None))
    return c


def cover_angles(r):
    """History facts that may go on the cover. The cover tells how the winner won, so the loser's
    runs, highs and records stay off it; a losing streak that goes on is part of the result."""
    g_win = "away" if r["away_score"] > r["home_score"] else "home"
    return [a for a in r.get("angles", []) if a["side"] == g_win or a["kind"] == "losing_streak"]


def cover_candidates(r):
    g_win = "away" if r["away_score"] > r["home_score"] else "home"
    g_lose = other(g_win)
    W, L = short(r, g_win), short(r, g_lose)
    margin = abs(r["away_score"] - r["home_score"])
    periods = r["periods"]
    lead_before_last, _ = period_lead(periods[-2]) if len(periods) > 1 else (None, 0)
    last = periods[-1]
    last_win = "away" if last["away_pts"] > last["home_pts"] else "home"
    max_lead = max((p[f"{g_win}_total"] - p[f"{g_lose}_total"]) for p in periods)
    road = "客場" if g_win == "away" else "主場"
    c = []
    big = [a for a in cover_angles(r) if a["score"] >= 9]
    if big:
        c.append(("c_hist_" + big[0]["kind"], big[0]["head"]))
    n_ot = len(periods) - 4
    if n_ot > 0:
        ot = "延長賽" if n_ot == 1 else ("雙延長" if n_ot == 2 else f"{zh_num(n_ot)}度延長")
        c += [("c_ot", f"{W}{ot}擊退{L}"), ("c_ot2", f"{ot}大戰 {W}勝出"), ("c_ot3", f"{W}{ot}險勝{L}")]
    elif lead_before_last == g_lose:
        c += [("c_comeback", f"{W}末節逆轉{L}"), ("c_comeback2", f"{W}末節翻盤"), ("c_comeback3", f"{W}{road}逆轉勝")]
    elif last_win == g_lose and max_lead - margin >= 8:
        c += [("c_hold", f"{W}頂住末節反撲"), ("c_hold2", f"{W}守住領先 擊退{L}"), ("c_hold3", f"{W}{road}力退{L}")]
    elif margin >= 20:
        c += [("c_rout", f"{W}{road}大勝{L}"), ("c_rout2", f"{W}狂勝{L}"), ("c_rout3", f"{W}痛擊{L}")]
    elif margin <= 3:
        c += [("c_close", f"{W}驚險擊退{L}"), ("c_close2", f"{W}險勝{L}"), ("c_close3", f"{W}{road}險勝")]
    else:
        c += [("c_win", f"{W}擊退{L}"), ("c_win2", f"{W}{road}拿下{L}"), ("c_win3", f"{W}收下勝利")]
    return c


STREAK_KINDS = ("streak_end", "streak_extend", "streak_snap", "losing_streak")


def big_game(r):
    """The winner's standout line (30+ points, or 20+ points with 15+ rebounds) as a cover fact, or None."""
    g_win = "away" if r["away_score"] > r["home_score"] else "home"
    big = [p for p in (r.get("box") or {}).get(g_win, []) if p["pts"] >= 30 or (p["pts"] >= 20 and p["reb"] >= 15)]
    if not big:
        return None
    p = max(big, key=lambda p: (p["pts"], p["reb"]))
    reb = f" {p['reb']} 籃板" if p["reb"] >= 10 else ""
    return {"kind": "big_game", "side": g_win, "player": p["name"], "sub": f"{p['name']} {p['pts']} 分{reb}"}


def _lead_with(angles, star):
    """Put the standout player behind records and an ended losing streak (score 9+) and ahead of the rest."""
    top = [a for a in angles if a.get("score", 0) >= 9]
    rest = [a for a in angles if a.get("score", 0) < 9]
    if any(a.get("player") == star["player"] for a in top):
        return angles
    own = next((a for a in rest if a.get("player") == star["player"]), None)
    if own and own["kind"].endswith("_pts"):    # his points high already gives the number and says more
        star = own
    return top + [star] + [a for a in rest if a.get("player") != star.get("player")
                           and not a["kind"].startswith("season_")]


def cover_sub(r, headline=""):
    """A standout winning player first; otherwise game context (what the score alone doesn't say),
    then streaks and records. With the history database: facts from angles.game_angles (records, TPBL career highs,
    streaks, real comeback margin from play-by-play)."""
    angles = [a for a in cover_angles(r) if a["head"] != headline]
    star = big_game(r)
    # a record already in the headline is that player's line; don't repeat them underneath
    if star and any(a["head"] == headline and a["player"] == star["player"] for a in cover_angles(r)):
        star = None
    if angles and star:
        angles = _lead_with(angles, star)
    if angles:
        sub, kinds = [], set()
        for a in angles:
            k = a["kind"].split("_")[0]
            if k in kinds or (a["kind"] == "losing_streak" and any(x in kinds for x in ("streak",))):
                continue
            if len("　".join(sub + [a["sub"]])) > 30:
                continue
            sub.append(a["sub"]); kinds.add(k)
            if len(sub) == 2:
                break
        r["_cover_kinds"] = {a["kind"] for a in angles if a["sub"] in sub}
        if sub:
            return "　".join(sub)
    g_win = "away" if r["away_score"] > r["home_score"] else "home"
    g_lose = other(g_win)
    W, L = short(r, g_win), short(r, g_lose)
    sub = []
    ctx = dict(game_context(r, g_win, len(r["periods"]) - 1))
    if "deficit" in ctx:
        sub.append(f"{W}{ctx['deficit'].replace('還落後', '落後')}逆轉")
    for side, nm in ((g_lose, L), (g_win, W)):
        t = streak_text(r, side)
        if t:
            sub.append(nm + t)
    form = r.get("form") or {}
    lf, wf = form.get(g_lose), form.get(g_win)
    if wf and lf and len(sub) < 2:
        sub.append(f"戰績 {W} {wf['wins']}勝{wf['losses']}敗・{L} {lf['wins']}勝{lf['losses']}敗")
    if star:
        sub = [star["sub"]] + [s for s in sub if len(star["sub"] + "　" + s) <= 30]
    return "　".join(sub[:2])


# -------------------------------------------------------------------------- planner
def _phrase(head):
    """Headline with team/player names, periods and numbers removed, for repeat checks."""
    import re
    h = re.sub(r"[0-9–\- ]+", "", head)
    for w in list(TEAM_SHORT.values()) + ["首節", "次節", "第三節", "末節", "延長賽", "第二延長", "第三延長", "半場"]:
        h = h.replace(w, "")
    return h


QUIET = ["雙方互不相讓", "誰也不讓誰", "比分交替上升", "差距始終不大"]


FAMILIES = {"dominate": ("open_strong", "extend", "final_cruise"),
            "tight": ("tight", "open_close", "tie_score", "tie_even"),
            "rally": ("cut", "flip"),
            "hold": ("hold_lead", "hold_qwin", "hold_even")}


THEME = {"steals": "steal", "stl": "steal", "three_hot": "three", "threes": "three", "fg_hot": "shoot",
         "eff": "shoot", "opp_cold": "shoot", "paint": "inside", "blk": "inside", "reb": "glass", "second": "glass",
         "multi10": "spread", "spread": "spread", "run": "run"}


def _idea_family(tid):
    for fam, prefixes in FAMILIES.items():
        if any(tid.startswith(pfx) for pfx in prefixes):
            return fam
    return None


def plan(r, recent=()):
    """One headline + subline per slide. Headline phrasings never repeat within the post and
    avoid phrasings from recent posts. Sublines explain the period (game context + the most
    telling stat), never restate numbers already on the slide, and don't reuse a stat type."""
    used_phrase, used_tid, used_kind, used_players = set(), set(), set(), set()
    recent = set(recent)
    star_names = set()

    def choose(cands):
        for avoid_recent in (True, False):
            for cand in cands:
                ph = _phrase(cand[1])
                for nm in star_names:
                    ph = ph.replace(nm, "")
                if ph in used_phrase or cand[0] in used_tid or (avoid_recent and ph in recent):
                    continue
                return cand, ph
        return cands[0], _phrase(cands[0][1])

    cov, ph = choose(cover_candidates(r))
    used_phrase.add(ph); used_tid.add(cov[0])
    cover_sub_text = cover_sub(r, cov[1])
    cover_has_streak = cov[0].startswith("c_hist_streak") or bool(set(STREAK_KINDS) & r.get("_cover_kinds", set()))
    for p in r["periods"]:
        for s in ("away", "home"):
            for t in p["top_scorers"][s]:
                star_names.add(t["name"])

    periods = []
    used_family = set()
    n = len(r["periods"])
    for i in range(n):
        (tid, head, accent, want), ph = choose(period_candidates(r, i))
        fam = _idea_family(tid)
        parts, used_here = [], set()
        if fam and fam in used_family and i < n - 1:
            # same story as an earlier slide (e.g. "特攻 keeps pulling away"): lead with a fresh angle
            alt = [(k, hd, sc, None) for k, t, sc, hd in stat_insights(r, i, accent) if k not in used_kind]
            alt += [(k, hd, sc, who) for k, t, sc, who, hd, sd in player_insights(r, i, accent)
                    if sd == accent and (who is None or who not in used_players) and k not in ("multi10", "spread") or
                    (sd == accent and who is None and k not in used_kind)]
            alt = [a for a in alt if _phrase(a[1]) not in used_phrase]
            if alt:
                k, head, sc, who = max(alt, key=lambda a: a[2])
                used_here.update((k, THEME.get(k, k))); used_kind.add(k)
                if who:
                    used_players.add(who)
                ph = _phrase(head); tid = "insight_" + k
        used_phrase.add(ph); used_tid.add(tid)
        if fam:
            used_family.add(fam)
        if want:
            ctx = dict(game_context(r, accent, i))
            if want in ctx and want not in used_kind:
                parts.append(ctx[want]); used_kind.add(want)
        pool = [(k, t, sc, None, "team") for k, t, sc, _ in stat_insights(r, i, accent)]
        # player facts only for the team in the slide's colour: praising the other team in this colour reads wrong
        pool += [(k, t, sc, who, "player") for k, t, sc, who, _, sd in player_insights(r, i, accent) if sd == accent]
        pool.sort(key=lambda x: -x[2])
        head_names = {nm for nm in star_names if nm in head}
        st_last = streak_text(r, accent) if i == n - 1 and not cover_has_streak else ""
        limit = 1 if (st_last and parts) else 2
        for k, t, sc, who, cat in pool:
            if len(parts) >= limit:
                break
            if k in used_here or THEME.get(k, k) in used_here:
                continue
            if who and (who in used_players or who in head_names):
                continue
            if cat == "team" and (k in used_kind or "team" in used_here):
                continue
            if k in ("multi10", "spread") and k in used_kind:
                continue
            if len("，".join(parts + [t])) > 28:
                continue
            for side_ in ("away", "home"):     # don't name the same team twice in one subline
                nm = short(r, side_)
                if t.startswith(nm) and any(nm in x for x in parts):
                    t = t[len(nm):]
            parts.append(t); used_here.update((cat, k, THEME.get(k, k))); used_kind.add(k)
            if who:
                used_players.add(who)
        if st_last and len("，".join(parts)) + len(st_last) <= 28:
            parts.append(short(r, accent) + st_last if not parts else st_last)
        if i == n - 1 and n > 4 and not any("延長" in x for x in parts):
            parts.insert(0, "延長賽才分出勝負" if n == 5 else ("兩度" if n == 6 else zh_num(n - 4) + "度") + "延長才分出勝負")
            parts = parts[:2]
        if not parts:
            q = next((x for x in QUIET if x not in used_kind), QUIET[0])
            parts.append(q); used_kind.add(q)
        periods.append((head, "，".join(parts), accent))
    r["_plan"] = {"cover": (cov[1], cover_sub_text), "periods": periods, "phrases": sorted(used_phrase)}
    return r["_plan"]


def period_headline(r, i):
    """(headline, subline, accent_side) for period i, from the carousel plan."""
    return (r.get("_plan") or plan(r))["periods"][i]


def cover_headline(r):
    """(headline, subline) for the cover, from the carousel plan."""
    return (r.get("_plan") or plan(r))["cover"]
