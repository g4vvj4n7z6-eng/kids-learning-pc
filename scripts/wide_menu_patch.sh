#!/bin/bash
# Keep a user copy of Cinnamon's menu applet with the 900 px width cap raised, so the menu can be 75% of the
# screen. Runs as root after every apt/dpkg run (/etc/apt/apt.conf.d/99-wide-menu), so the copy always matches
# the installed Cinnamon. Installed as /usr/local/bin/wide-menu-patch by light_menu.sh.
set -eu
SYSTEM=/usr/share/cinnamon/applets/menu@cinnamon.org
USER_NAME=user
COPY=/home/$USER_NAME/.local/share/cinnamon/applets/menu@cinnamon.org
MAX_WIDTH=1800

[ -f "$SYSTEM/applet.js" ] || exit 0
if ! grep -q "^const POPUP_MAX_WIDTH = 900;" "$SYSTEM/applet.js"; then
  # Cinnamon changed this line: drop the copy so the stock menu is used rather than a stale one.
  rm -rf "$COPY"
  exit 0
fi
staging=$(mktemp -d)
cp -r "$SYSTEM/." "$staging/"
sed -i "s/^const POPUP_MAX_WIDTH = 900;/const POPUP_MAX_WIDTH = $MAX_WIDTH;/" "$staging/applet.js"
if ! cmp -s "$staging/applet.js" "$COPY/applet.js" 2>/dev/null; then
  mkdir -p "$(dirname "$COPY")"
  rm -rf "$COPY"
  mv "$staging" "$COPY"
  chown -R "$USER_NAME:$USER_NAME" "$(dirname "$COPY")"
  chmod -R u+rwX,go+rX "$COPY"
else
  rm -rf "$staging"
fi
