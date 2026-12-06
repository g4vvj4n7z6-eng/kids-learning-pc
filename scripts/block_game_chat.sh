#!/bin/bash
# Keep the games offline-only: block the public lobbies and server lists where strangers chat,
# plus the Powder Toy save browser (user-uploaded saves and comments) and Matrix chat links (Feudal Tactics menu). Single-player is untouched.
# Run on the computer with sudo. Re-running replaces the block; --undo removes it.
set -eu
HOSTS=/etc/hosts
BEGIN="# BEGIN game-chat-block"
END="# END game-chat-block"
NAMES="servers.luanti.org servers.minetest.net
lobby.wildfiregames.com
server.wesnoth.org add-ons.wesnoth.org
widelands.org
meta.freeciv.org
coordinator.openttd.org turn.openttd.org stun.openttd.org
online.supertuxkart.net
powdertoy.co.uk static.powdertoy.co.uk
matrix.to app.element.io"

cp -n "$HOSTS" "$HOSTS.before-game-block"
# drop the earlier one-off Luanti lines and any previous block
sed -i -e "/^$BEGIN\$/,/^$END\$/d" -e '/^0\.0\.0\.0 servers\.\(luanti\.org\|minetest\.net\)$/d' "$HOSTS"
[ "${1:-}" = "--undo" ] && { echo "unblocked"; exit 0; }
{
  echo "$BEGIN"
  for name in $NAMES; do printf '0.0.0.0 %s\n:: %s\n' "$name" "$name"; done
  echo "$END"
} >> "$HOSTS"
grep -c '^0\.0\.0\.0 ' "$HOSTS" | xargs echo "blocked names:"
