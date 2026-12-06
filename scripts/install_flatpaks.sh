#!/bin/bash
# Install Flathub apps listed in a file into the "media" Flatpak installation (/media/Media/Flatpak, the 1 TB disk).
# One app at a time, so one bad app never stops the rest. Usage: install_flatpaks.sh LIST [LOG]
set -u
LIST=$1
LOG=${2:-$HOME/setup/install_flatpaks.log}
echo "START $(date +%T) $(wc -l < "$LIST") apps" >> "$LOG"
while read -r app; do
  [ -z "$app" ] && continue
  if flatpak info "$app" >/dev/null 2>&1; then echo "HAVE $app" >> "$LOG"; continue; fi
  if sudo -n flatpak --installation=media install -y --noninteractive flathub "$app" >> "$LOG.detail" 2>&1; then
    echo "OK   $app" >> "$LOG"
  else
    echo "FAIL $app" >> "$LOG"
  fi
done < "$LIST"
echo "EXIT $(date +%T)" >> "$LOG"
