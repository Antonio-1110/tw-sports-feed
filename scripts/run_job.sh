#!/usr/bin/env bash
# Runs one pipeline job, on GitHub Actions (.github/workflows/pipeline.yml). The home server only
# starts those runs (server/tick.sh).
#
#   JOB      results | stories | storypub | radar | remind | igcheck | listposts | delete | probe | <pipeline.py job>
#   CATCHUP  1 = morning/noon catch-up pass (results only)
#   SINGLE   1 = one results pass and stop (manual runs and the daily catch-up); otherwise stay up and re-check every 10 minutes while a game is in its window
# Needs IG_TOKEN, IG_USER_ID, IG_PUBLISH, GITHUB_TOKEN, SITE_URL, CHROME_PATH, TZ in the environment.
set -u
rc=0   # results/stories: 1 = something in the last pass failed; the rest still ran, and the run shows red
unsaved=0   # 1 = a push failed: GitHub doesn't know what this run did, so publish nothing more
JOB="${JOB:-results}"; CATCHUP="${CATCHUP:-0}"; SINGLE="${SINGLE:-0}"

git config user.name "pipeline-bot"
git config user.email "pipeline-bot@users.noreply.github.com"

commit() {
  for d in outputs docs state data probe/out; do [ -e "$d" ] && git add -A "$d"; done
  if git diff --cached --quiet; then echo "nothing new"; else
    git commit -q -m "pipeline: $1 $(date +%F_%H%M)"
    for try in 1 2 3 4; do
      git pull -q --rebase && git push -q && return 0
      git rebase --abort 2>/dev/null
      echo "push failed (try $try of 4)"
      [ "$try" = "4" ] || sleep $((try * 10))
    done
    echo "FAILED to push '$1'"
    unsaved=1; rc=1; return 1
  fi
}

publish() {
  if [ "$unsaved" = "1" ]; then echo "not publishing $1: an earlier push failed"; rc=1; return; fi
  python publish.py "$1" || rc=1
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
  storypub)  python pipeline.py storypub || rc=1; commit stories; publish stories; commit "stories published"; exit $rc ;;
  results)
    # once a day: every league's history databases (server/archive.py then copies them to the laptop's HDD)
    [ "$CATCHUP" = "1" ] && { python pipeline.py archive || true; commit archive; }
    token_rc=0
    if [ "$CATCHUP" = "1" ]; then
      export LOOKBACK_DAYS="${LOOKBACK_DAYS:-4}"      # the laptop can be off for more than 2 days
      python publish.py token || token_rc=1           # once a day: warn before Instagram access runs out
    fi
    for i in $(seq 1 27); do
      rc=$unsaved
      last=0
      if [ "$CATCHUP" = "1" ] || [ "$SINGLE" = "1" ] || [ "$i" = "27" ]; then last=1; fi
      # upcoming-game stories: rendered fresh and published 22 h before tip-off
      python pipeline.py storypub || rc=1
      commit stories
      publish stories
      commit "stories published"
      python pipeline.py results || rc=1
      python publish.py prepare || rc=1
      commit results
      LAST_PASS=$last publish results
      commit published
      [ "$i" = "1" ] && { python publish.py cleanup || true; }
      if [ "$last" = "1" ] || [ "$unsaved" = "1" ]; then break; fi
      python3 gate.py || break
      sleep 600
      git pull -q --rebase || git rebase --abort
    done
    exit $((rc | token_rc)) ;;
  *)         python pipeline.py "$JOB" || rc=1; commit "$JOB"; exit $rc ;;
esac
