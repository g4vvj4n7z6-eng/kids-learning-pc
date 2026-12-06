#!/bin/bash
# Install the extras on the kids' PC (run from ~/setup as an admin; `--undo` removes them):
#   daily backup of the children's work, daily safety self-check, ad blocker in Firefox,
#   break and bedtime reminders, kids-say (message to the screen), kids-speak ("Opening ..." voice in lg-run).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CHILD="${KIDS_USER:-user}"
CHILD_HOME="/home/$CHILD"
POLICY=/etc/firefox/policies/policies.json
UBLOCK_ID="uBlock0@raymondhill.net"

if [ "${1:-}" = "--undo" ]; then
    sudo systemctl disable --now kids-work-backup.timer kids-pc-check.timer 2>/dev/null || true
    sudo rm -f /etc/systemd/system/kids-work-backup.{service,timer} /etc/systemd/system/kids-pc-check.{service,timer} \
        /usr/local/sbin/kids-work-backup /usr/local/sbin/kids-pc-check /usr/local/bin/kids-say \
        /usr/local/bin/kids-speak /usr/local/bin/kids-reminders "$CHILD_HOME/.config/autostart/kids-reminders.desktop"
    sudo python3 - "$POLICY" "$UBLOCK_ID" <<'EOF'
import json, sys
path, ext = sys.argv[1], sys.argv[2]
data = json.load(open(path)); data["policies"].get("ExtensionSettings", {}).pop(ext, None)
json.dump(data, open(path, "w"), indent=1)
EOF
    sudo systemctl daemon-reload
    echo "extras removed (backups in /media/Media/Backups/kids-work are kept)"
    exit 0
fi

sudo install -m 755 "$HERE/kids_speak.sh" /usr/local/bin/kids-speak
sudo install -m 755 "$HERE/kids_say.sh" /usr/local/bin/kids-say
sudo install -m 755 "$HERE/kids_work_backup.sh" /usr/local/sbin/kids-work-backup
sudo install -m 755 "$HERE/kids_pc_check.py" /usr/local/sbin/kids-pc-check
sudo install -m 755 "$HERE/kids_reminders.py" /usr/local/bin/kids-reminders
sudo install -d /etc/kids-pc
sudo install -m 644 "$HERE/../config/backup-exclude.txt" /etc/kids-pc/backup-exclude.txt
[ -e /etc/kids-pc/reminders.json ] || sudo install -m 644 "$HERE/../config/reminders.json" /etc/kids-pc/reminders.json
sudo install -m 644 "$HERE"/../config/kids-*.service "$HERE"/../config/kids-*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now kids-work-backup.timer kids-pc-check.timer

# Ad blocker for the online learning sites, forced in by Firefox policy (installs on Firefox's next start online).
sudo python3 - "$POLICY" "$UBLOCK_ID" <<'EOF'
import json, sys
path, ext = sys.argv[1], sys.argv[2]
data = json.load(open(path))
data["policies"].setdefault("ExtensionSettings", {})[ext] = {
    "installation_mode": "force_installed",
    "install_url": "https://addons.mozilla.org/firefox/downloads/latest/ublock-origin/latest.xpi",
    "private_browsing": True,
}
json.dump(data, open(path, "w"), indent=1)
print("Firefox policy: uBlock Origin forced in")
EOF

# Reminders run in the children's own desktop session.
sudo -u "$CHILD" mkdir -p "$CHILD_HOME/.config/autostart"
sudo -u "$CHILD" tee "$CHILD_HOME/.config/autostart/kids-reminders.desktop" >/dev/null <<'EOF'
[Desktop Entry]
Type=Application
Name=Break and bedtime reminders
Exec=/usr/local/bin/kids-reminders
NoDisplay=true
X-GNOME-Autostart-enabled=true
EOF
echo "extras installed; settings: /etc/kids-pc/reminders.json, report: /var/log/kids-pc-check.txt"
