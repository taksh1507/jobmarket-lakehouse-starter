#!/bin/bash
# Update the dashboard on the EC2 server in place, keeping the old copy for rollback.
# Usage (as ec2-user):  bash update-ec2.sh <commit>
#                       bash update-ec2.sh rollback
set -euo pipefail

APP=/opt/jobmarket
OLD=/opt/jobmarket-old
SERVICES=$(cd /etc/systemd/system && ls jobmarket*.service)

if [ "${1:-}" = "rollback" ]; then
    [ -d "$OLD" ] && [ -L "$APP" ] || { echo "Nothing to roll back"; exit 1; }
    sudo systemctl stop $SERVICES
    sudo rm "$APP"
    sudo mv "$OLD" "$APP"
    sudo systemctl start $SERVICES
    echo "ROLLED BACK"
    exit 0
fi

COMMIT=${1:?give the commit to install}
[[ "$COMMIT" =~ ^[0-9a-f]{40}$ ]] || { echo "Give the full 40-character commit"; exit 1; }
NEW=/opt/jobmarket-${COMMIT:0:7}
# Refuse to run twice over a previous update
if [ ! -d "$APP" ] || [ -L "$APP" ] || [ -e "$OLD" ] || [ -e "$NEW" ]; then
    echo "An earlier update is still in place; nothing changed"
    exit 1
fi

WORK=$(mktemp -d "$HOME/update.XXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

echo "== downloading code and Node"
curl -fsSL "https://github.com/taksh1507/jobmarket-lakehouse-starter/archive/$COMMIT.tar.gz" -o app.tar.gz
NODE=node-v22.14.0-linux-x64
curl -fsSLO "https://nodejs.org/dist/v22.14.0/$NODE.tar.xz"
curl -fsSL https://nodejs.org/dist/v22.14.0/SHASUMS256.txt | grep " $NODE.tar.xz\$" | sha256sum -c -
tar -xJf "$NODE.tar.xz"
export PATH="$WORK/$NODE/bin:$PATH"

sudo mkdir "$NEW"
sudo chown ec2-user:ec2-user "$NEW"
tar -xzf app.tar.gz -C "$NEW" --strip-components=1

echo "== installing (the old site stays up)"
"$APP/venv/bin/python" -m venv "$NEW/venv"
TMPDIR="$WORK" "$NEW/venv/bin/pip" install --no-cache-dir -q -e "$NEW[analytics,api]"
(cd "$NEW/frontend" && npm ci --cache "$WORK/npm" --no-audit --no-fund && npm run build && rm -rf node_modules)

echo "== switching over"
# If anything fails here, bring the site back up
trap 'sudo systemctl start $SERVICES' ERR
sudo systemctl stop $SERVICES
# Carry over collected data and history
if [ -d "$APP/.cache" ]; then cp -a "$APP/.cache" "$NEW/"; fi
if [ -d "$APP/data" ]; then mkdir -p "$NEW/data"; cp -a "$APP/data/." "$NEW/data/"; fi
# Make the new version collect at once instead of after the old six-hour wait
STATUS="$NEW/.cache/jobmarket/live_status.json"
if [ -f "$STATUS" ]; then
    "$NEW/venv/bin/python" -c 'import json,sys,pathlib
p = pathlib.Path(sys.argv[1]); body = json.loads(p.read_text()); body["next_attempt_at"] = None
p.write_text(json.dumps(body))' "$STATUS"
fi
sudo mv "$APP" "$OLD"
sudo ln -s "$NEW" "$APP"
sudo systemctl start $SERVICES
trap - ERR
sleep 10
systemctl is-active $SERVICES nginx
echo "UPDATE COMPLETE - rollback with: bash update-ec2.sh rollback"
