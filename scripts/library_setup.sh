#!/usr/bin/env bash
# Offline Library on the computer: serves every finished .zim in /media/Media/Library/zim at http://127.0.0.1:8090
# (this computer only). Installs config/kiwix-library-refresh and config/kiwix-library.service, so there is one
# copy of each. The catalogue is rebuilt at a start only when books were added or removed.
# Run with sudo once (keep config/ beside scripts/); run "kiwix-library-refresh" after adding files.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CONFIG="$HERE/../config"
CHILD="${KIDS_USER:-user}"

install -m 755 "$CONFIG/kiwix-library-refresh" /usr/local/bin/kiwix-library-refresh
sed "s/^User=user$/User=$CHILD/" "$CONFIG/kiwix-library.service" > /etc/systemd/system/kiwix-library.service
systemctl daemon-reload
systemctl enable kiwix-library.service
systemctl restart --no-block kiwix-library.service
echo "library service started; the first catalogue build reads every book (journalctl -fu kiwix-library)"
