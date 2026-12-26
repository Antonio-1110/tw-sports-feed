#!/usr/bin/env bash
# Runs one pipeline job, on GitHub Actions (.github/workflows/pipeline.yml). The home server only
# starts those runs (server/tick.sh).
#
#   JOB      results | site | stories | storypub | radar | remind | igcheck | listposts | delete | probe | <pipeline.py job>
#   CATCHUP  1 = morning/noon catch-up pass (results only)
#   SINGLE   1 = one results pass and stop (manual runs and the daily catch-up); otherwise stay up and re-check every 10 minutes while a game is in its window
# Needs IG_TOKEN, IG_USER_ID, IG_PUBLISH, GITHUB_TOKEN, SITE_URL, CHROME_PATH, TZ in the environment.
set -u
JOB="${JOB:-results}"; CATCHUP="${CATCHUP:-0}"; SINGLE="${SINGLE:-0}"

git config user.name "pipeline-bot"
git config user.email "pipeline-bot@users.noreply.github.com"

commit() {
  for d in outputs docs state data probe/out; do [ -e "$d" ] && git add -A "$d"; done
  if git diff --cached --quiet; then echo "nothing new"; else
    git commit -q -m "pipeline: $1 $(date +%F_%H%M)"
    git pull -q --rebase && git push -q
  fi
}

case "$JOB" in
  probe)     python probe/fetch.py; commit probe ;;
  teamcolours) python tools/team_colours.py; commit teamcolours ;;
  visualcheck) python tools/check_visuals.py ;;
  radar)     python radar.py weekly; python radar.py sync; commit radar ;;
  remind)    python radar.py remind; commit remind ;;
  igcheck)   python publish.py check; python publish.py cleanup || true ;;
  listposts) python publish.py list ;;
  delete)    python publish.py delete ;;
  storypub)  python pipeline.py storypub; commit stories; python publish.py stories; commit "stories published" ;;
  results)
    # once a day: every league's history databases (server/archive.py then copies them to the laptop's HDD)
    [ "$CATCHUP" = "1" ] && { python pipeline.py archive || true; commit archive; }
    for i in $(seq 1 27); do
      # upcoming-game stories: rendered fresh and published 23 h before tip-off
      python pipeline.py storypub || true
      commit stories
      python publish.py stories || true
      commit "stories published"
      python pipeline.py results
      python publish.py prepare
      commit results
      python publish.py results
      commit published
      [ "$i" = "1" ] && { python publish.py cleanup || true; }
      if [ "$CATCHUP" = "1" ] || [ "$SINGLE" = "1" ]; then break; fi
      python3 gate.py || break
      sleep 600
      git pull -q --rebase
    done ;;
  *)         python pipeline.py "$JOB"; commit "$JOB" ;;
esac
