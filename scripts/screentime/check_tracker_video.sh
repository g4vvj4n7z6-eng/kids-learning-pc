#!/usr/bin/env bash
# Proves rule 3: sound from Firefox (as with a lesson video) keeps the clock running with no keyboard or mouse.
# A click starts an almost silent tone (like pressing play), then nothing is touched for over 3 minutes.
set -uo pipefail
export DISPLAY=:0 XAUTHORITY=$HOME/.Xauthority XDG_RUNTIME_DIR=/run/user/$(id -u)
export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus
DB=$HOME/.local/share/screentime/usage.db
DIR=/tmp/screentime-check
mkdir -p "$DIR"

total() { python3 -c "import sqlite3; print(round(sqlite3.connect('$DB').execute('select coalesce(sum(seconds),0) from usage').fetchone()[0]))"; }
streams() { pactl -f json list sink-inputs | python3 -c 'import json,sys; print([(s["properties"].get("application.process.binary"), "paused" if s["corked"] else "playing") for s in json.load(sys.stdin)])'; }

python3 - "$DIR/tone.wav" <<'EOF'
import math, struct, sys, wave
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000)
    w.writeframes(b"".join(struct.pack("<h", int(3 * math.sin(i / 8))) for i in range(8000 * 360)))
EOF
cat > "$DIR/play.html" <<'EOF'
<!DOCTYPE html><title>Screen Time sound check</title>
<button style="position:fixed;inset:0;font-size:40px" onclick="document.querySelector('audio').play()">Play</button>
<audio src="tone.wav" loop></audio>
EOF

cinnamon-screensaver-command -d >/dev/null 2>&1
setsid firefox --new-window "file://$DIR/play.html" >/dev/null 2>&1 < /dev/null &
sleep 8
win=$(xdotool search --sync --onlyvisible --name "Screen Time sound check" | head -1)
xdotool windowactivate --sync "$win"
eval "$(xdotool getwindowgeometry --shell "$win")"
xdotool mousemove $((X + WIDTH / 2)) $((Y + HEIGHT / 2)) click 1
sleep 3
echo "sound: $(streams)"
echo "focused: $(xdotool getactivewindow getwindowname)"
sleep 130; a=$(total); sleep 60; b=$(total)
echo "3 no input for 3+ minutes, Firefox playing sound: +$((b - a)) s in 60 s"
wmctrl -ic "$(printf '0x%08x' "$win")"
sleep 3
xdotool search --onlyvisible --class nemo-desktop windowactivate 2>/dev/null
c=$(total); sleep 60; d=$(total)
echo "4 sound stopped, no input: +$((d - c)) s in 60 s"
rm -rf "$DIR"
python3 -c "
import sqlite3, datetime
for row in sqlite3.connect('$DB').execute('select app, detail, round(seconds) from usage where day=? order by seconds desc', (datetime.date.today().isoformat(),)):
    print('  ', row)"
