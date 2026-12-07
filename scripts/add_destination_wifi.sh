#!/bin/bash
# Save the destination home's Wi-Fi before the PC leaves, so it joins by itself the first time it is
# switched on there (a saved Wi-Fi does not need to be in range when it is added).
# A person runs it in a terminal they type into; the password is asked for twice and never shown:
#   ssh -t support@<pc> 'cd <folder>/scripts && sudo bash add_destination_wifi.sh "<Wi-Fi name>"'
# Keep the single quotes around the remote command: without them ssh splits a name with a space in it.
# Add --hidden after the name if the Wi-Fi does not broadcast its name. Made for WPA2 or WPA2/WPA3 home
# Wi-Fi; a WPA3-only network needs `wifi-sec.key-mgmt sae` instead. The password is in nmcli's arguments,
# visible in the process list, for the moment the command runs.
set -euo pipefail
USAGE="usage: add_destination_wifi.sh '<Wi-Fi name>' [--hidden]"
if [ "$#" -lt 1 ] || [ "$#" -gt 2 ] || [ -z "$1" ] || { [ "$#" = 2 ] && [ "$2" != "--hidden" ]; }; then
    echo "$USAGE"
    echo "A name with spaces must arrive as one quoted word; got $# words: $*"
    exit 1
fi
SSID="$1"
HIDDEN=no
[ "${2:-}" = "--hidden" ] && HIDDEN=yes

if nmcli -t -f NAME connection show | grep -qxF -- "$SSID"; then
    echo "\"$SSID\" is already saved; delete it first (nmcli connection delete \"$SSID\") to change its password"
    exit 1
fi
read -r -s -p "Wi-Fi password for \"$SSID\" (not shown): " PSK
echo
read -r -s -p "Type it once more: " AGAIN
echo
if [ "$PSK" != "$AGAIN" ]; then
    echo "The two entries did not match; nothing saved."
    exit 1
fi
if [ "${#PSK}" -lt 8 ] || [ "${#PSK}" -gt 63 ]; then
    echo "A Wi-Fi password is 8 to 63 characters; nothing saved."
    exit 1
fi
if ! nmcli connection add type wifi con-name "$SSID" ssid "$SSID" wifi.hidden "$HIDDEN" \
        wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$PSK" \
        connection.autoconnect yes connection.autoconnect-priority 10 >/dev/null; then
    echo "NetworkManager refused it; nothing saved."
    exit 1
fi
echo "saved \"$SSID\": this PC joins it by itself when it is in range"
