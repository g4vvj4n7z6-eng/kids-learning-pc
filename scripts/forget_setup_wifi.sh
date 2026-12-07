#!/bin/bash
# Forget the Wi-Fi of the place where this PC was set up, once the PC has moved away from it.
# For a Wi-Fi-only PC that must stay online (and reachable) until it leaves the builder's home.
# Installed by install_forget_wifi.sh; runs some minutes after every boot (kids-pc-forget-setup-wifi.timer).
#   setup Wi-Fi in range                      -> do nothing (still at the setup place)
#   other networks in range, setup one is not -> checked SCANS times, then delete the saved profile
#                                                (and its password) and remove this job
#   no networks seen at all                   -> do nothing (a failed scan must not decide)
# FORGET_DRY_RUN=1 only says what it would do. FORGET_TEST_SSID / FORGET_WAIT are for tests.
set -u
UUID="@UUID@"
SCANS=3
WAIT="${FORGET_WAIT:-120}"   # seconds between scans: a router that restarts after a power cut gets time to come back
DRY="${FORGET_DRY_RUN:-0}"
UNIT=kids-pc-forget-setup-wifi

remove_job() {
    [ "$DRY" = 1 ] && { echo "dry run: would remove this job"; return; }
    systemctl disable "$UNIT.timer" >/dev/null 2>&1
    rm -f "/etc/systemd/system/$UNIT.timer" "/etc/systemd/system/$UNIT.service" /usr/local/sbin/forget-setup-wifi
}

nmcli -g connection.uuid connection show "$UUID" >/dev/null 2>&1
found=$?
if [ "$found" = 10 ]; then   # nmcli's "no such connection"; any other failure is not proof that it is gone
    echo "setup Wi-Fi profile is already gone"
    remove_job
    exit 0
elif [ "$found" != 0 ]; then
    echo "NetworkManager did not answer (nmcli exit $found); doing nothing"
    exit 0
fi
SSID="${FORGET_TEST_SSID:-$(nmcli --escape no -g 802-11-wireless.ssid connection show "$UUID")}"
[ -n "$SSID" ] || { echo "could not read the setup Wi-Fi name; doing nothing"; exit 0; }

misses=0
for scan in $(seq "$SCANS"); do
    seen=$(nmcli --escape no -t -f SSID device wifi list --rescan yes 2>/dev/null | grep -v '^$')
    if grep -qxF -- "$SSID" <<<"$seen"; then
        echo "setup Wi-Fi is in range; keeping it"
        exit 0
    fi
    [ -n "$seen" ] && misses=$((misses + 1))
    [ "$scan" -lt "$SCANS" ] && sleep "$WAIT"
done
if [ "$misses" -lt "$SCANS" ]; then
    echo "scans saw no networks ($misses of $SCANS useful); doing nothing"
    exit 0
fi
if [ "$DRY" = 1 ]; then
    echo "dry run: setup Wi-Fi not in range on $SCANS scans; would delete its profile"
else
    nmcli connection delete uuid "$UUID" && echo "setup Wi-Fi profile deleted"
fi
remove_job
