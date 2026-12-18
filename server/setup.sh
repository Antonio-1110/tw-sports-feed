#!/usr/bin/env bash
# One-time setup of the home server (Ubuntu / Debian laptop). Run it over SSH as your normal user:
#
#   git clone --depth 1 https://github.com/Antonio-1110/tw-sports-feed.git ~/tw-sports-feed
#   (--depth 1 downloads only the latest files, not the ~170 MB of old history)
#   bash ~/tw-sports-feed/server/setup.sh
#
# It installs what the pipeline needs, asks for two tokens (typed input is hidden and stored only in
# ~/.config/tw-sports-feed/env, readable by you alone), keeps the laptop awake with the lid closed,
# checks everything works, and starts a timer that runs server/tick.sh every 10 minutes.
# Safe to run again (e.g. to replace a token).
set -euo pipefail
REPO="$HOME/tw-sports-feed"
CONF="$HOME/.config/tw-sports-feed"
ENVF="$CONF/env"
step() { printf '\n== %s\n' "$*"; }

step "1/7 System packages (asks for your sudo password)"
echo "Downloads a few hundred MB; takes 5-15 min. Progress is shown below."
echo "(On a fresh Ubuntu install, automatic updates may hold the package lock: apt waits up to 20 min.)"
APT="sudo apt-get -o DPkg::Lock::Timeout=1200"
$APT update
$APT install -y git curl python3 python3-venv python3-pip nodejs npm \
  fonts-noto-cjk fonts-noto-cjk-extra ca-certificates

step "2/7 Chrome (used to draw the posts)"
if [ "$(dpkg --print-architecture)" = "amd64" ]; then
  if ! command -v google-chrome > /dev/null; then
    curl -fL --progress-bar -o /tmp/chrome.deb https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
    sudo apt-get -o DPkg::Lock::Timeout=1200 install -y /tmp/chrome.deb && rm -f /tmp/chrome.deb
  else
    echo "already installed"
  fi
  CHROME=/usr/bin/google-chrome
else
  CHROME=""      # not amd64: use Playwright's Chromium (installed in step 3)
fi

step "3/7 Code and Python packages"
[ -d "$REPO/.git" ] || git clone --depth 1 https://github.com/Antonio-1110/tw-sports-feed.git "$REPO"
cd "$REPO"
git pull -q --rebase
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip | tail -1
pip install --progress-bar on requests playwright beautifulsoup4 pillow pytest | { grep -v '^Requirement already' || true; }
if [ -z "$CHROME" ]; then
  python -m playwright install --with-deps chromium > /dev/null
  CHROME="$(python -c 'from playwright.sync_api import sync_playwright as s; p=s().start(); print(p.chromium.executable_path); p.stop()')"
fi
echo "Installing the fonts the posts use (npm)..."
(cd render && npm install --no-fund --no-audit)
echo "Running the tests..."
if ! python -m pytest tests -q > /tmp/tw-sports-setup-tests.txt 2>&1; then
  tail -30 /tmp/tw-sports-setup-tests.txt; echo "Tests failed - see above. Nothing was changed after this point."; exit 1
fi
tail -1 /tmp/tw-sports-setup-tests.txt

step "4/7 Tokens"
mkdir -p "$CONF"; chmod 700 "$CONF"
old_ig=""; old_gh=""
if [ -f "$ENVF" ]; then
  old_ig="$(sed -n 's/^IG_TOKEN=//p' "$ENVF")"; old_gh="$(sed -n 's/^GITHUB_TOKEN=//p' "$ENVF")"
fi
echo "The two prompts below hide what you type or paste: nothing appears. Paste, then press Enter."
echo "Instagram: the never-expiring Page token (the same one saved as the IG_TOKEN secret on GitHub)."
read -rsp "  IG_TOKEN (input hidden${old_ig:+; Enter keeps the saved one}): " ig; echo
echo "GitHub: a fine-grained token for Antonio-1110/tw-sports-feed only, with"
echo "  Contents: Read and write, Issues: Read and write (github.com/settings/personal-access-tokens/new)."
read -rsp "  GITHUB_TOKEN (input hidden${old_gh:+; Enter keeps the saved one}): " gh; echo
ig="$(printf '%s' "${ig:-$old_ig}" | tr -d '[:space:]')"; gh="$(printf '%s' "${gh:-$old_gh}" | tr -d '[:space:]')"
[ -n "$ig" ] && [ -n "$gh" ] || { echo "Both tokens are needed. Run this script again."; exit 1; }
umask 077
cat > "$ENVF" <<EOF
IG_TOKEN=$ig
GITHUB_TOKEN=$gh
IG_USER_ID=17841456820490649
IG_PUBLISH=on
IG_DELETE=off
SITE_URL=https://antonio-1110.github.io/tw-sports-feed
CHROME_PATH=$CHROME
EOF
chmod 600 "$ENVF"
unset ig gh old_ig old_gh

# git push uses the token from the env file at run time; it is never written into the repo's config.
# The empty first entry clears any GitHub login saved elsewhere on this machine (global credential
# store, an older token), which git would otherwise try first.
git config --unset-all credential.helper 2>/dev/null || true
git config --add credential.helper ''
git config --add credential.helper '!f() { echo username=x-access-token; echo "password=$GITHUB_TOKEN"; }; f'
git config user.name "pipeline-bot"
git config user.email "pipeline-bot@users.noreply.github.com"

step "5/7 Checking the tokens"
set -a; . "$ENVF"; set +a
export TZ=Asia/Taipei
out="$(python publish.py check 2>&1 || true)"
echo "$out" | grep -E "^(account|delete permission)" || { echo "$out" | tail -15; echo "Instagram check failed - see above"; exit 1; }
if GIT_TERMINAL_PROMPT=0 git push --dry-run -q origin HEAD; then echo "GitHub push: OK"; else
  echo "GitHub push failed. Git is using these logins, in order:"; git config --show-origin --get-all credential.helper
  echo "Check the token has Contents: Read and write on Antonio-1110/tw-sports-feed."; exit 1; fi

step "6/7 Keep the laptop awake with the lid closed"
sudo mkdir -p /etc/systemd/logind.conf.d
printf '[Login]\nHandleLidSwitch=ignore\nHandleLidSwitchExternalPower=ignore\nHandleLidSwitchDocked=ignore\n' \
  | sudo tee /etc/systemd/logind.conf.d/tw-sports-lid.conf > /dev/null
sudo systemctl mask -q sleep.target suspend.target hibernate.target hybrid-sleep.target
echo "Lid and sleep settings take full effect after the next reboot."

step "7/7 The 10-minute timer"
mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/tw-sports-tick.service" <<EOF
[Unit]
Description=tw-sports-feed tick (posts results and stories when due)
Wants=network-online.target
After=network-online.target

[Service]
Type=oneshot
ExecStart=/bin/bash $REPO/server/tick.sh
TimeoutStartSec=50min
EOF
cat > "$HOME/.config/systemd/user/tw-sports-tick.timer" <<EOF
[Unit]
Description=Run the tw-sports-feed tick every 10 minutes

[Timer]
OnCalendar=*:0/10
AccuracySec=1s
Persistent=false

[Install]
WantedBy=timers.target
EOF
sudo loginctl enable-linger "$USER"      # run the timer even when nobody is logged in
systemctl --user daemon-reload
systemctl --user enable --now tw-sports-tick.timer
systemctl --user list-timers tw-sports-tick.timer --no-pager

cat <<EOF

Done. The laptop now checks every 10 minutes and posts results and stories when they are due.
  Last runs:   journalctl --user -u tw-sports-tick -n 50 --no-pager
  Next run:    systemctl --user list-timers tw-sports-tick.timer
  Pause:       systemctl --user stop tw-sports-tick.timer     (start again: ... start ...)
  New token:   bash ~/tw-sports-feed/server/setup.sh
EOF
