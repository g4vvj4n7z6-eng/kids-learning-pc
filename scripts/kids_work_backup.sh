#!/bin/bash
# Daily backup of the children's own work (drawings, projects, game saves and progress) to the data disk.
# Installed as /usr/local/sbin/kids-work-backup, run by kids-work-backup.timer.
# Timeshift leaves /home out, so without this nothing the children make is backed up.
# Each day is a full-looking folder; unchanged files are hard links to the day before, so they take no space.
# Downloaded content (game add-ons, star catalogues, Gaia Sky data) and caches are left out:
# see /etc/kids-pc/backup-exclude.txt.
set -euo pipefail
CHILD="${KIDS_USER:-user}"
SRC="/home/$CHILD/"
DATA=/media/Media
DEST="$DATA/Backups/kids-work"
KEEP_DAYS=14
EXCLUDE=/etc/kids-pc/backup-exclude.txt

mountpoint -q "$DATA" || { echo "$(date '+%F %T') data disk not mounted, skipped"; exit 0; }
mkdir -p "$DEST"
today=$(date +%F)
previous=$(find "$DEST" -mindepth 1 -maxdepth 1 -type d -name '20*' ! -name "$today" | sort | tail -1)
link=()
[ -n "$previous" ] && link=(--link-dest="$previous")

nice -n 19 ionice -c3 rsync -a --delete --delete-excluded --exclude-from="$EXCLUDE" "${link[@]}" "$SRC" "$DEST/$today/"
touch "$DEST/$today"

# keep the newest KEEP_DAYS days
find "$DEST" -mindepth 1 -maxdepth 1 -type d -name '20*' | sort | head -n -"$KEEP_DAYS" | xargs -r rm -rf
echo "$(date '+%F %T') backed up $(du -sh "$DEST/$today" | cut -f1) to $DEST/$today ($(find "$DEST" -mindepth 1 -maxdepth 1 -type d -name '20*' | wc -l) days kept)"
