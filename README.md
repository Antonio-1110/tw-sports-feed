# tw-sports-feed

Automated Taiwan sports posts for Instagram / Facebook. TPBL first.

## What runs where

GitHub Actions (`.github/workflows/pipeline.yml`) runs `pipeline.py` on a schedule. All times are Taiwan time.

| Job | When | What it does |
|---|---|---|
| `results` | every 30 min, 17:05–00:35 | Finds newly finished games and waits until the box score adds up. Then it renders the result carousel into `outputs/results/<date>_<id>/`. |
| `stories` | Mon + Thu 09:17 | Renders upcoming-game stories and a Business Suite checklist into `outputs/stories/<date>/`. It also publishes the calendar files and the bio page to `docs/` (GitHub Pages). |

You can run either job by hand: **Actions → pipeline → Run workflow** and type `results` or `stories`.

## Your part

1. **Results:** open the newest folder in `outputs/results/` and post the PNGs as a carousel.
2. **Stories (Mon/Thu):** open `outputs/stories/<date>/checklist.html`. In Meta Business Suite, upload each story, add a link sticker with the link shown, and schedule it for the time shown. Games listed under 下次批次 get built in the next run, once the teams' in-between games are done.

## One-time setup

- **Settings → Pages:** source "Deploy from a branch", branch `main`, folder `/docs`.
  - Private repos need GitHub Pro for Pages. Pro is free with the GitHub Student Developer Pack. Otherwise, make the repo public.
- **Settings → Actions → General → Workflow permissions:** "Read and write".

## Layout

- `tpbl/`: the TPBL API scraper, the Traditional Chinese headline and subline engine (`narrative.py`), and the calendar files (`calendar_links.py`).
- `render/`: result carousels (`render.py` split layout, `themes.py` paper and poster layouts) and upcoming stories (`preview.py`).
- `state/`: games already posted, headline history (so phrasing isn't repeated) and layout rotation.
- `fixtures/`: saved real API responses, for testing without network.
