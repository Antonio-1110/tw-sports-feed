"""Readable, ASCII-only names shared by calendar files, result folders, slides and stories:
   tpbl-20261204-dea-vs-kings   (league - date - away - vs - home)"""


def game_slug(league, date, away_key, home_key):
    return f"{league}-{str(date).replace('-', '')}-{away_key}-vs-{home_key}"


def result_slug(r):
    return game_slug(r.get("league", "tpbl"), r["date"], r["away"]["key"], r["home"]["key"])
