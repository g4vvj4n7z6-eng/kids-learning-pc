#!/usr/bin/env bash
# Install Screen Time for the logged-in user on the computer, start it now, and start it at every login.
# Run on the computer from the folder holding the screentime_*.py files.  --undo removes it (keeps the usage data).
set -euo pipefail

BIN="$HOME/.local/share/screentime/bin"
AUTOSTART="$HOME/.config/autostart"
MENU="$HOME/.local/share/applications/screentime.desktop"
PARTS=(tracker widget)

stop_running() {  # match on the python process only, never on this shell's own command line
    for part in "${PARTS[@]}"; do
        for pid in $(pgrep -f "screentime_$part.py" || true); do
            [ "$(cat "/proc/$pid/comm" 2>/dev/null)" = "python3" ] && kill "$pid" || true
        done
    done
    # an earlier tracker version listened through `xinput test-xi2 --root`; clear any it left behind
    for pid in $(pgrep -x xinput || true); do
        grep -qa "test-xi2" "/proc/$pid/cmdline" 2>/dev/null && kill "$pid" || true
    done
}

stop_running
if [ "${1:-}" = "--undo" ]; then
    rm -rf "$BIN" "$MENU" "$AUTOSTART"/screentime-*.desktop
    echo "Screen Time removed (usage data kept in ~/.local/share/screentime)"
    exit 0
fi

mkdir -p "$BIN" "$AUTOSTART" "$(dirname "$MENU")"
cp screentime_core.py screentime_tracker.py screentime_widget.py screentime_report.py "$BIN/"

for part in "${PARTS[@]}"; do
    cat > "$AUTOSTART/screentime-$part.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Screen Time $part
Exec=/usr/bin/python3 $BIN/screentime_$part.py
NoDisplay=true
Terminal=false
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=5
EOF
done

cat > "$MENU" <<EOF
[Desktop Entry]
Type=Application
Name=Screen Time
Comment=How long the computer was used, and on which apps
Exec=/usr/bin/python3 $BIN/screentime_report.py
Icon=preferences-system-time
Terminal=false
Categories=Utility;
EOF

export DISPLAY="${DISPLAY:-:0}" XAUTHORITY="${XAUTHORITY:-$HOME/.Xauthority}"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
export DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=$XDG_RUNTIME_DIR/bus}"
for part in "${PARTS[@]}"; do
    setsid /usr/bin/python3 "$BIN/screentime_$part.py" > /dev/null 2>&1 < /dev/null &
done
sleep 3
for part in "${PARTS[@]}"; do
    pgrep -f "screentime_$part.py" > /dev/null && echo "$part running" || echo "$part NOT running"
done
