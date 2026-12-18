#!/usr/bin/env bash
# One tick of the home server, run every 10 minutes by the systemd timer that server/setup.sh installs.
# Decides what is due (tick.py), skips quickly when nothing is, otherwise runs the same job script
# GitHub Actions uses. Logs: journalctl --user -u tw-sports-tick -n 100
set -uo pipefail
REPO="${REPO:-$HOME/tw-sports-feed}"
ENVF="${ENVF:-$HOME/.config/tw-sports-feed/env}"

exec 9>"$REPO/.tick.lock"
flock -n 9 || { echo "previous tick still running; skipping"; exit 0; }

set -a; . "$ENVF"; set +a          # IG_TOKEN, GITHUB_TOKEN, IG_USER_ID, IG_PUBLISH, SITE_URL, CHROME_PATH
export TZ=Asia/Taipei
cd "$REPO"
. .venv/bin/activate

git pull -q --rebase || { echo "git pull failed (network?) - trying again next tick"; exit 0; }

JOB=results; CATCHUP=0
while IFS='=' read -r k v; do
  case "$k" in name) JOB="$v" ;; catchup) CATCHUP="$v" ;; esac
done < <(python3 tick.py)

if [ "$JOB" = "results" ]; then
  if [ "$CATCHUP" = "1" ]; then gate_args="--with-stories --catchup"; else gate_args="--with-stories"; fi
  python3 gate.py $gate_args > /tmp/tw-sports-gate.txt 2>&1 || { echo "$(date +%H:%M) nothing due"; exit 0; }
  cat /tmp/tw-sports-gate.txt
fi

echo "$(date '+%F %H:%M') job=$JOB catchup=$CATCHUP"
python -m pytest tests -q -x > /tmp/tw-sports-tests.txt 2>&1 || {
  echo "tests failed - nothing posted"; tail -20 /tmp/tw-sports-tests.txt; exit 1; }
JOB="$JOB" CATCHUP="$CATCHUP" SINGLE=1 bash scripts/run_job.sh
