#!/bin/sh
# Say a short sentence aloud on the kids' PC (installed as /usr/local/bin/kids-speak).
# Uses the Indian-English flite voice when it is installed, otherwise speech-dispatcher.
# Silent when LG_QUIET=1 (the hang test sets it, so tests never talk through the speakers).
[ "${LG_QUIET:-0}" = 1 ] && exit 0
[ -n "$*" ] || exit 0
VOICE=/usr/local/share/flite/cmu_us_axb.flitevox
if command -v flite >/dev/null 2>&1 && [ -e "$VOICE" ]; then
    exec flite -voice "$VOICE" -t "$*"
elif command -v spd-say >/dev/null 2>&1; then
    exec spd-say --wait "$*"
fi
