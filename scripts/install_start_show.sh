#!/bin/bash
# A start the family can see and hear, instead of half a minute of black TV:
#   - a start-up animation from the moment the graphics start until the desktop is ready
#     (start_animation.py; if it cannot start, the still "Starting up" picture from start_picture.py);
#   - a chime on the PC's own speaker and on the TV 15 to 20 seconds after Linux starts (start_chime.sh),
#     so they know it is on even if the TV shows nothing, and that the TV's sound works.
# The animation shows once per start of the PC, never over the login screen after a logout.
# Run on the kids' PC from scripts/, with config/ beside it:
#   sudo bash install_start_show.sh
#   sudo KIDS_USER=<child's login> bash install_start_show.sh     if the login is not "user"
#   sudo bash install_start_show.sh --undo
# Takes effect at the next start. What the animation reports goes to /run/kids-start.log.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CHILD="${KIDS_USER:-user}"
SHARE=/usr/local/share/kids-pc
LIBRARY=/usr/local/lib/kids-pc
LAUNCHER=/usr/local/sbin/kids-start-splash-launch
LIGHTDM_FILE=/etc/lightdm/lightdm.conf.d/60-kids-splash.conf
CHIME_UNIT=/etc/systemd/user/kids-start-chime.service
EMOJI_FONT=/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf

if [ "${1:-}" = "--undo" ]; then
    systemctl --global disable kids-start-chime.service >/dev/null 2>&1 || true
    rm -f "$LIGHTDM_FILE" "$LAUNCHER" "$CHIME_UNIT" "$LIBRARY/start_scene.py" "$SHARE/starting.png" \
        /usr/local/bin/kids-start-animation /usr/local/bin/kids-start-splash /usr/local/bin/kids-start-chime
    rm -rf "$SHARE/start" "$LIBRARY/__pycache__"
    rmdir --ignore-fail-on-non-empty "$SHARE" "$LIBRARY" 2>/dev/null || true
    echo "start-up animation and chime removed; the next start is plain again"
    exit 0
fi

id "$CHILD" >/dev/null 2>&1 || { echo "no login called $CHILD; set KIDS_USER"; exit 1; }
python3 -c "import cairo, gi, PIL, Xlib; gi.require_version('Gtk', '3.0'); gi.require_foreign('cairo')" 2>/dev/null \
    || { echo "needs: sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-xlib python3-pil"; exit 1; }
[ -r "$EMOJI_FONT" ] || { echo "needs the colour emoji font: sudo apt install fonts-noto-color-emoji"; exit 1; }
# Check everything the parts need before touching the system, so a missing piece cannot half-install it.
CHIME_SOUND=/usr/share/sounds/LinuxMint/stereo/desktop-login.ogg
WALLPAPER=/usr/share/backgrounds/linuxmint-wallpapers/jbaer_wave.jpg
for needed in "$HERE/../config/kids-start-chime.service" "$CHIME_SOUND" "$WALLPAPER"; do
    [ -r "$needed" ] || { echo "missing: $needed"; exit 1; }
done
command -v pactl >/dev/null && command -v paplay >/dev/null \
    || { echo "needs pactl and paplay: sudo apt install pulseaudio-utils"; exit 1; }
OTHER="$(grep -rsl '^display-setup-script' /etc/lightdm 2>/dev/null | grep -v "$LIGHTDM_FILE" || true)"
[ -z "$OTHER" ] || { echo "another lightdm display-setup-script is already set in: $OTHER"; exit 1; }

install -d "$SHARE" "$LIBRARY" "$(dirname "$LIGHTDM_FILE")"
install -m 644 "$HERE/start_scene.py" "$LIBRARY/start_scene.py"
install -m 755 "$HERE/start_animation.py" /usr/local/bin/kids-start-animation
install -m 755 "$HERE/start_picture.py" /usr/local/bin/kids-start-splash
install -m 755 "$HERE/start_chime.sh" /usr/local/bin/kids-start-chime
python3 "$HERE/make_start_art.py" "$SHARE/start"
python3 "$HERE/make_start_picture.py" "$SHARE/starting.png"

{
    echo '#!/bin/sh'
    echo '# Run by lightdm (display-setup-script) as soon as the X server is up. Must return at once.'
    echo '# The animation; if it cannot start for any reason, the plain "Starting up" picture instead.'
    echo '# Anything either of them reports goes to /run/kids-start.log.'
    echo '# Once per start of the PC: after a logout the same script runs again for the login screen, which has'
    echo '# no desktop to wait for, and the picture would cover it.'
    echo '[ -e /run/kids-start.shown ] && exit 0'
    echo ': > /run/kids-start.shown'
    echo '# The time limit is a second, outside guard: whatever happens inside, the screen is given back.'
    echo 'setsid timeout -k 5 150 sh -c "nice -n 5 /usr/local/bin/kids-start-animation || /usr/local/bin/kids-start-splash" >/run/kids-start.log 2>&1 &'
    echo 'exit 0'
} > "$LAUNCHER"
chmod 755 "$LAUNCHER"
{
    echo "# Kids' PC: a start-up animation from the moment the graphics start until the desktop is ready."
    echo "[Seat:*]"
    echo "display-setup-script=$LAUNCHER"
} > "$LIGHTDM_FILE"

# The chime belongs to the child's session only: a remote support login must not set it off.
sed "s/^ConditionUser=user$/ConditionUser=$CHILD/" "$HERE/../config/kids-start-chime.service" > "$CHIME_UNIT"
systemctl --global enable kids-start-chime.service >/dev/null
echo "installed for the login \"$CHILD\"; restart the PC to see and hear it"
