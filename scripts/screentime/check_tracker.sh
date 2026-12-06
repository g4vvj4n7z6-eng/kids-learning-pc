#!/usr/bin/env bash
# Proves the tracker's rules on the computer's real screen. Prints the seconds added in each phase (~8 minutes):
#  1 mouse in use                                   -> counts
#  2 a game left open playing music, past the grace -> stops
#  3 nothing at all                                  -> stops
# (Firefox sound with no input is proved by check_tracker_video.sh.)
set -uo pipefail
export DISPLAY=:0 XAUTHORITY=$HOME/.Xauthority XDG_RUNTIME_DIR=/run/user/$(id -u)
export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus
DB=$HOME/.local/share/screentime/usage.db

total() { python3 -c "import sqlite3; print(round(sqlite3.connect('$DB').execute('select coalesce(sum(seconds),0) from usage').fetchone()[0]))"; }
wiggle() { for _ in $(seq "$1"); do xdotool mousemove_relative -- 3 0; sleep 2.5; xdotool mousemove_relative -- -3 0; sleep 2.5; done; }
streams() { pactl -f json list sink-inputs | python3 -c 'import json,sys; print([(s["properties"].get("application.process.binary"), "paused" if s["corked"] else "playing") for s in json.load(sys.stdin)])'; }

cinnamon-screensaver-command -d >/dev/null 2>&1
setsid pingus >/dev/null 2>&1 < /dev/null &
sleep 12
xdotool search --sync --onlyvisible --class pingus windowactivate 2>/dev/null
a=$(total); wiggle 8; b=$(total)
echo "1 mouse moving for 40 s, Pingus in front: +$((b - a)) s"
echo "  sound: $(streams)"
sleep 130; c=$(total); sleep 60; d=$(total)
echo "2 no input, Pingus playing music: +$((c - b)) s in the first 130 s (2-minute grace), +$((d - c)) s in the next 60 s"
pkill -x pingus; sleep 2

xdotool search --onlyvisible --class nemo-desktop windowactivate 2>/dev/null
g=$(total); sleep 60; h=$(total)
echo "3 no input, no sound, desktop: +$((h - g)) s in 60 s"
echo "today by app:"
python3 -c "
import sqlite3, datetime
for row in sqlite3.connect('$DB').execute('select app, detail, round(seconds) from usage where day=? order by seconds desc', (datetime.date.today().isoformat(),)):
    print('  ', row)"
