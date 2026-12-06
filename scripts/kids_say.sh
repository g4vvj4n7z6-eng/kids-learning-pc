#!/bin/sh
# Put a big message on the children's screen and read it aloud (installed as /usr/local/bin/kids-say).
#   kids-say "Dinner in 5 minutes"
# Run from a remote login (e.g. ssh support@<pc>), it switches to the child's desktop session by itself.
set -eu
TEXT="$*"
[ -n "$TEXT" ] || { echo 'usage: kids-say "message"' >&2; exit 2; }
CHILD="${KIDS_USER:-user}"
if [ "$(id -un)" != "$CHILD" ]; then
    uid=$(id -u "$CHILD")
    exec sudo -n -u "$CHILD" env DISPLAY=:0 XAUTHORITY="/home/$CHILD/.Xauthority" \
        XDG_RUNTIME_DIR="/run/user/$uid" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" \
        KIDS_USER="$CHILD" "$0" "$@"
fi
MARKUP=$(printf '%s' "$TEXT" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g')
kids-speak "$TEXT" >/dev/null 2>&1 &
setsid zenity --info --no-wrap --title="Message" --timeout="${KIDS_SAY_SECONDS:-120}" \
    --text="<span size='xx-large'>$MARKUP</span>" >/dev/null 2>&1 &
