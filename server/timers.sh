#!/usr/bin/env bash
# Installs the home server's systemd timers (no sudo needed; server/setup.sh calls it too):
#   tw-sports-daily.timer  09:10 every day -> server/tick.sh daily (site, catch-up, archive, plan) (runs at boot if the laptop was off)
#   tw-sports-games.timer  written by plan.py: tip-off + 2 h for results, tip-off - 23 h for stories
# Replaces the old every-10-minutes tw-sports-tick.timer. Safe to run again.
set -euo pipefail
REPO="$HOME/tw-sports-feed"
U="$HOME/.config/systemd/user"
mkdir -p "$U"

if systemctl --user list-unit-files tw-sports-tick.timer > /dev/null 2>&1; then
  systemctl --user disable --now tw-sports-tick.timer 2>/dev/null || true
  rm -f "$U/tw-sports-tick.timer" "$U/tw-sports-tick.service"
fi

for mode in daily games; do
  arg=$([ "$mode" = games ] && echo game || echo daily)
  cat > "$U/tw-sports-$mode.service" <<EOF
[Unit]
Description=tw-sports-feed $mode run
Wants=network-online.target
After=network-online.target

[Service]
Type=oneshot
ExecStart=/bin/bash $REPO/server/tick.sh $arg
TimeoutStartSec=6h
EOF
done

cat > "$U/tw-sports-daily.timer" <<EOF
[Unit]
Description=tw-sports-feed daily run (schedule refresh, catch-up, plan game timers)

[Timer]
OnCalendar=*-*-* 09:10:00 Asia/Taipei
AccuracySec=1s
Persistent=true

[Install]
WantedBy=timers.target
EOF

cd "$REPO"
python3 plan.py --write || echo "(no game timer yet: nothing due in the next 36 h)"
systemctl --user daemon-reload
systemctl --user enable --now tw-sports-daily.timer
[ -f "$U/tw-sports-games.timer" ] && systemctl --user enable -q tw-sports-games.timer && systemctl --user restart tw-sports-games.timer
systemctl --user list-timers 'tw-sports-*' --no-pager
