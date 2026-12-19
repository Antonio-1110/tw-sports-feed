# tw-sports-feed

Automated Taiwan sports posts for Instagram / Facebook. TPBL first.

## What runs where

The home server (a laptop, set up with `server/setup.sh`) runs everything. All times are Taiwan time.

| Run | When | What it does |
|---|---|---|
| daily | 09:10 every day (at boot if the laptop was off) | Refreshes the schedule, posts any game that was missed, and on Mon + Thu renders the story batch and Business Suite checklist into `outputs/stories/<date>/` and publishes the calendar files and bio page to `docs/`. Then `plan.py` sets the game timer for the next 36 h. |
| game | tip-off + 2 h | Waits until the box score adds up, then renders the result carousel into `outputs/results/<date>_<id>/` and posts it. Re-checks every 10 min until the game is posted or its window closes. |
| story | tip-off − 22 h (TPBL, PLG), retried hourly for 5 h | Renders and posts the upcoming-game story. |

See the plan: `python3 plan.py`. Next runs: `systemctl --user list-timers 'tw-sports-*'`.

The event radar (`radar.py`) is paused: nothing schedules it. Run it by hand if needed: **Actions → pipeline → Run workflow** with `radar` or `remind`. GitHub Actions has no schedule of its own, so the same page also runs any other job by hand.

## Your part

1. **Results:** open the newest folder in `outputs/results/` and post the PNGs as a carousel.
2. **Stories (Mon/Thu):** open `outputs/stories/<date>/checklist.html`. In Meta Business Suite, upload each story, add a link sticker with the link shown, and schedule it for the time shown. Games listed under 下次批次 get built in the next run, once the teams' in-between games are done.

## One-time setup

- **Settings → Pages:** source "Deploy from a branch", branch `main`, folder `/docs`.
  - Private repos need GitHub Pro for Pages. Pro is free with the GitHub Student Developer Pack. Otherwise, make the repo public.
- **Settings → Actions → General → Workflow permissions:** "Read and write".

## Layout

- `sources/hbl.py`: HBL (high school league) collector. It opens hbl.com.tw in headless Chromium, because the box scores are drawn by the page, and saves standings, games and every finished game's box score to `data/hbl/<season>/<division>/`. Collection only: nothing posts from it yet. Run it by hand with `python sources/hbl.py collect` on the server, or **Actions → pipeline → Run workflow** with `hbl`. `python sources/hbl.py standouts` lists the big games and per-game leaders from what is saved. Division ids for a new season come from the URL after 切換賽事 on the site's 賽程戰績 page (`DIVISIONS` at the top of the file).
- `tpbl/`: the TPBL API scraper, the Traditional Chinese headline and subline engine (`narrative.py`), and the calendar files (`calendar_links.py`).
- `render/`: result carousels (`render.py` split layout, `themes.py` paper and poster layouts) and upcoming stories (`preview.py`).
- `state/`: games already posted, headline history (so phrasing isn't repeated) and layout rotation.
- `fixtures/`: saved real API responses, for testing without network.
