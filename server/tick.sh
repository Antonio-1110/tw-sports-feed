#!/usr/bin/env bash
# One run of the home server. Two systemd timers start it (installed by server/timers.sh):
#   tick.sh daily  09:10 every day: Mon/Thu story batch, catch-up of any missed game, refresh the
#                  schedule, then plan.py writes the game timer for the next 36 h
#   tick.sh game   at the times plan.py wrote (tip-off + 2 h for results, tip-off - 22 h for stories);
#                  keeps checking every 10 min while a game is in its results window
# Every run re-plans at the end, so a moved game is picked up. The event radar is paused (run it by
# hand from GitHub Actions if needed). Logs: journalctl --user -u 'tw-sports-*' -n 100
set -uo pipefail
MODE="${1:-game}"
REPO="${REPO:-$HOME/tw-sports-feed}"
ENVF="${ENVF:-$HOME/.config/tw-sports-feed/env}"

exec 9>"$REPO/.tick.lock"
flock -w 900 9 || { echo "another run still busy after 15 min; skipping"; exit 0; }

set -a; . "$ENVF"; set +a          # IG_TOKEN, GITHUB_TOKEN, IG_USER_ID, IG_PUBLISH, SITE_URL, CHROME_PATH
export TZ=Asia/Taipei
cd "$REPO"
. .venv/bin/activate

replan() {
  if python3 plan.py --write; then
    systemctl --user daemon-reload && systemctl --user restart tw-sports-games.timer
  else
    systemctl --user stop tw-sports-games.timer 2>/dev/null || true
  fi
}

git pull -q --rebase || {
  echo "git pull failed (network?)"
  [ "$MODE" = "daily" ] || exit 0          # a game run's timer fires again; the daily one must still plan
}

if [ "$MODE" = "game" ]; then
  python3 gate.py --with-stories || { echo "$(date +%H:%M) nothing due"; exit 0; }
fi

echo "$(date '+%F %H:%M') mode=$MODE"
python -m pytest tests -q -x > /tmp/tw-sports-tests.txt 2>&1 || {
  echo "tests failed - nothing posted"; tail -20 /tmp/tw-sports-tests.txt; replan; exit 1; }

if [ "$MODE" = "daily" ]; then
  case "$(date +%u)" in 1|4) JOB=stories SINGLE=1 bash scripts/run_job.sh ;; esac
  JOB=results CATCHUP=1 SINGLE=1 bash scripts/run_job.sh    # also refreshes the schedule cache
else
  JOB=results CATCHUP=0 SINGLE=0 bash scripts/run_job.sh    # loops every 10 min until the window closes
fi
replan
