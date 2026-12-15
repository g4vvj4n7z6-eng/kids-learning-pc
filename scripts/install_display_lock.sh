#!/bin/bash
# Lock the kids' PC to one picture size on its HDMI port, whatever TV it meets:
#   - a fixed display profile (EDID, from make_edid.py) that offers only that size at 60 Hz with stereo sound,
#     so the boot splash, the X server, the desktop and the Display settings can choose nothing else
#     (no 4096x2160 "wider than the TV" pick on a 4K set, no layout built for one size shown at another);
#   - the HDMI port forced on, so picture and sound are sent even when the TV is slow to start, in standby,
#     or its cable does not pass the "TV present" signal. The desktop then never starts without a screen
#     (Cinnamon breaks when it does);
#   - no 30-second wait at the boot menu after a power cut or an interrupted start.
# Run on the kids' PC, next to make_edid.py:
#   sudo bash install_display_lock.sh [1080p|720p] [connector]     defaults: 1080p HDMI-A-2 (ls /sys/class/drm)
#   sudo bash install_display_lock.sh --undo
# Takes effect at the next start. Limit: a second screen on another port becomes an extended desktop.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
FIRMWARE=/lib/firmware/edid/kids-display.bin
GRUB_FILE=/etc/default/grub.d/60-kids-display.cfg
HOOK=/etc/initramfs-tools/hooks/kids-edid

if [ "${1:-}" = "--undo" ]; then
    rm -f "$FIRMWARE" "$GRUB_FILE" "$HOOK"
    update-grub 2>&1 | tail -1
    echo "display lock removed; the TV's own picture sizes return at the next start"
    exit 0
fi

SIZE="${1:-1080p}"
CONNECTOR="${2:-HDMI-A-2}"
case "$SIZE" in
    1080p) TIMING=1920x1080@60 ;;
    720p) TIMING=1280x720@60 ;;
    *) echo "size must be 1080p or 720p"; exit 1 ;;
esac
STATUS_FILE="$(ls -d /sys/class/drm/card*-"$CONNECTOR" 2>/dev/null | head -1)/status"
[ -e "$STATUS_FILE" ] || { echo "no connector called $CONNECTOR; see: ls /sys/class/drm"; exit 1; }
[ "$(cat "$STATUS_FILE")" = connected ] \
    || echo "WARNING: nothing is plugged into $CONNECTOR right now. Check it is the port the TV will use."
grep -q '^CONFIG_DRM_LOAD_EDID_FIRMWARE=y' "/boot/config-$(uname -r)" \
    || { echo "this kernel cannot load a display profile (CONFIG_DRM_LOAD_EDID_FIRMWARE)"; exit 1; }

install -d /lib/firmware/edid
python3 "$HERE/make_edid.py" "$SIZE" "$FIRMWARE"
chmod 644 "$FIRMWARE"
[ "$(stat -c %s "$FIRMWARE")" = 256 ] || { echo "the display profile was not written"; exit 1; }

{
    echo "# Kids' PC: fixed $SIZE display profile on $CONNECTOR, port forced on (install_display_lock.sh)."
    echo "GRUB_CMDLINE_LINUX_DEFAULT=\"\$GRUB_CMDLINE_LINUX_DEFAULT drm.edid_firmware=$CONNECTOR:edid/kids-display.bin video=$CONNECTOR:${TIMING}D\""
    echo "# After a power cut or a start that was switched off half-way, the boot menu otherwise waits 30 seconds."
    echo "GRUB_RECORDFAIL_TIMEOUT=0"
} > "$GRUB_FILE"

# The graphics driver loads after the disk is mounted today. If a later kernel loads it earlier, this keeps
# the profile within its reach; it is picked up the next time the early-boot image is rebuilt.
{
    echo '#!/bin/sh'
    echo 'case "$1" in prereqs) echo ""; exit 0 ;; esac'
    echo '. /usr/share/initramfs-tools/hook-functions'
    echo 'mkdir -p "${DESTDIR}/lib/firmware/edid"'
    echo 'cp /lib/firmware/edid/kids-display.bin "${DESTDIR}/lib/firmware/edid/"'
} > "$HOOK"
chmod 755 "$HOOK"

# Rebuild the early-boot image only when the graphics driver lives in it (then it loads before the disk).
if lsinitramfs "/boot/initrd.img-$(uname -r)" 2>/dev/null | grep -qE "/(i915|amdgpu|radeon|nouveau)\.ko"; then
    update-initramfs -u 2>&1 | tail -1
fi
update-grub 2>&1 | tail -1
ENTRIES=$(grep -c "drm.edid_firmware=$CONNECTOR:edid/kids-display.bin video=$CONNECTOR:${TIMING}D" /boot/grub/grub.cfg || true)
echo "boot entries carrying the lock: $ENTRIES"
[ "$ENTRIES" -gt 0 ] || { echo "the boot menu did not take the lock; check $GRUB_FILE and /etc/default/grub"; exit 1; }
