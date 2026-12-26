#!/usr/bin/env bash
# One tick of the home server. The laptop only keeps the time: it asks GitHub Actions to do the run
# (server/dispatch.py) and changes nothing in this folder except following origin/main.
# Two systemd timers start it (installed by server/timers.sh):
#   tick.sh daily  09:10 every day: calendar files + bio page (site job), catch-up of any missed
#                  game and of any story whose window is open, refresh the schedule, then plan.py writes the game timer for the next 36 h
#   tick.sh game   at the times plan.py wrote (tip-off + 2 h for results, tip-off - 23 h for stories);
#                  the GitHub run keeps checking every 10 min while a game is in its results window
# Every tick re-plans at the end, so a moved game is picked up. The event radar is paused (run it by
# hand from GitHub Actions if needed). Logs: journalctl --user -u 'tw-sports-*' -n 100
set -uo pipefail
MODE="${1:-game}"
REPO="${REPO:-$HOME/tw-sports-feed}"
ENVF="${ENVF:-$HOME/.config/tw-sports-feed/env}"

exec 9>"$REPO/.tick.lock"
flock -w 900 9 || { echo "another run still busy after 15 min; skipping"; exit 0; }

set -a; . "$ENVF"; set +a          # GITHUB_TOKEN
export TZ=Asia/Taipei
cd "$REPO"

replan() {
  if python3 plan.py --write; then
    systemctl --user daemon-reload && systemctl --user restart tw-sports-games.timer
  else
    systemctl --user stop tw-sports-games.timer 2>/dev/null || true
  fi
}

# Not fatal: GitHub works from its own current copy, so an old one here can only cause a spare run.
sync() { git pull -q --ff-only || echo "WARNING: this folder could not follow main (offline, or edited here?)"; }

sync
if [ "$MODE" = "game" ]; then
  python3 gate.py --with-stories || { echo "$(date +%H:%M) nothing due"; exit 0; }
fi

echo "$(date '+%F %H:%M') mode=$MODE"
rc=0
if [ "$MODE" = "daily" ]; then
  # one after the other, and wait: the plan below needs the schedule the results run refreshes
  python3 server/dispatch.py site --wait || rc=1            # calendar files + bio page, no story PNGs
  python3 server/dispatch.py results --catchup --wait || rc=1
  sync
  python3 server/archive.py || rc=1          # history databases -> the HDD
else
  python3 server/dispatch.py results --loop || rc=1
fi
replan
exit $rc
