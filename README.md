# tw-sports-feed

Automated Taiwan sports posts for Instagram / Facebook. TPBL first.

## What runs where

The home server (a laptop, set up with `server/setup.sh`) keeps the time, because GitHub's own schedule is late or skips runs. At each time below it starts the **pipeline** workflow on GitHub Actions, which does the work and commits the results. The laptop's folder only follows `main`: don't edit files there. All times are Taiwan time.

| Run | When | What it does |
|---|---|---|
| daily | 09:10 every day (at boot if the laptop was off) | Refreshes the schedule, posts any game that was missed, and on Mon + Thu renders the story batch and Business Suite checklist into `outputs/stories/<date>/` and publishes the calendar files and bio page to `docs/`. Then `plan.py` sets the game timer for the next 36 h. |
| game | tip-off + 2 h | Waits until the box score adds up, then renders the result carousel into `outputs/results/<date>_<id>/` and posts it. Re-checks every 10 min until the game is posted or its window closes. |
| story | tip-off − 22 h (TPBL, PLG), retried hourly for 5 h | Renders and posts the upcoming-game story as a 10 s video (`render/motion.py`). If filming or the upload fails, the still image goes out instead. Repo variable `STORY_VIDEO=off` goes back to stills. |

See the plan: `python3 plan.py`. Next runs: `systemctl --user list-timers 'tw-sports-*'`.

The event radar (`radar.py`) is paused: nothing schedules it. Run it by hand if needed: **Actions → pipeline → Run workflow** with `radar` or `remind`. GitHub Actions has no schedule of its own, so the same page also runs any other job by hand.

## Publishing

With setup complete and `IG_PUBLISH=on`, publishing is automated:

1. **Results:** GitHub Actions renders and publishes final-game carousels to Instagram. `outputs/results/` is the archive.
2. **Upcoming stories:** individual stories are rendered and published 22 hours before tip-off. The Monday/Thursday `outputs/stories/<date>/checklist.html` is a preview and optional manual fallback.

Only use the checklist manually if you have paused Instagram publishing or want to schedule the preview batch separately in Meta Business Suite. Upload each story, add the shown link sticker, and schedule it for the shown time. Games listed under 下次批次 are built in the next run, once the teams' in-between games are done.

## History archive

Every official game is kept with its date, score and player lines, for posts about past games:

| File | Leagues | Since |
|---|---|---|
| `data/history.sqlite` | TPBL | Oct 2024 |
| `data/plg.sqlite` | PLG | Dec 2020 |
| `data/volley.sqlite` | TPVL, 企業排球 (men + women) | Sep 2025, Oct 2021 |

The morning run updates them, then `server/archive.py` copies them to the laptop's HDD (`/mnt/data/tw-sports-archive`).

## History posts

Not in use yet; kept on the `history-posts` branch. `python3 history_finder.py` lists post ideas from the archive (on this day, `--records`, `--versus`), and `render/history_post.py` draws one idea as a slide and a moving story. Neither posts anything.

## One-time setup

- **Settings → Pages:** source "Deploy from a branch", branch `main`, folder `/docs`.
  - Private repos need GitHub Pro for Pages. Pro is free with the GitHub Student Developer Pack. Otherwise, make the repo public.
- **Settings → Actions → General → Workflow permissions:** "Read and write".

## Layout

- `tpbl/`: the TPBL API scraper, the Traditional Chinese headline and subline engine (`narrative.py`), and the calendar files (`calendar_links.py`).
- `render/`: result carousels (`render.py` split layout, `themes.py` paper and poster layouts) and upcoming stories (`preview.py`).
- `state/`: games already posted, headline history (so phrasing isn't repeated) and layout rotation.
- `fixtures/`: saved real API responses, for testing without network.
