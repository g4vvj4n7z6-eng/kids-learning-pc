#!/bin/bash
# For a Wi-Fi-only kids' PC that leaves the builder's home: it stays online on the builder's Wi-Fi until it
# goes, then forgets that Wi-Fi (and its password) by itself at the new home. Also keeps saved Wi-Fi passwords
# out of every Timeshift snapshot. Run on the kids' PC from ~/setup:
#   sudo bash install_forget_wifi.sh "<saved name of the setup Wi-Fi>"     names: nmcli connection show
#   sudo bash install_forget_wifi.sh --undo
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
UNIT=kids-pc-forget-setup-wifi
JOB=/usr/local/sbin/forget-setup-wifi

if [ "${1:-}" = "--undo" ]; then
    systemctl disable --now "$UNIT.timer" 2>/dev/null || true
    rm -f "/etc/systemd/system/$UNIT.timer" "/etc/systemd/system/$UNIT.service" "$JOB"
    systemctl daemon-reload
    echo "forget-setup-Wi-Fi job removed (the Timeshift exclude stays)"
    exit 0
fi

NAME="${1:?usage: install_forget_wifi.sh '<saved name of the setup Wi-Fi>' | --undo}"
UUID="$(nmcli -g connection.uuid connection show "$NAME" 2>/dev/null)" \
    || { echo "no saved connection called \"$NAME\"; see: nmcli connection show"; exit 1; }
[ "$(nmcli -g connection.type connection show "$UUID")" = 802-11-wireless ] \
    || { echo "\"$NAME\" is not a Wi-Fi connection"; exit 1; }

sed "s/@UUID@/$UUID/" "$HERE/forget_setup_wifi.sh" > "$JOB"
chmod 755 "$JOB"
install -m 644 "$HERE/../config/$UNIT.service" "$HERE/../config/$UNIT.timer" /etc/systemd/system/
systemctl daemon-reload
systemctl enable "$UNIT.timer"
python3 "$HERE/timeshift_exclude_wifi.py"
echo "check (changes nothing):"
FORGET_DRY_RUN=1 FORGET_WAIT=5 "$JOB"
