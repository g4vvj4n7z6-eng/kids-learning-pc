#!/bin/bash
# Start-up chime: tells the family the PC is on even if the TV shows nothing, and proves the TV's sound.
# Plays on every sound output (the PC's own speaker and the HDMI TV) as soon as the sound system is up,
# 15 to 20 seconds after Linux starts. Run by the user service kids-start-chime.service.
SOUND="${KIDS_CHIME_SOUND:-/usr/share/sounds/LinuxMint/stereo/desktop-login.ogg}"
[ -r "$SOUND" ] || { echo "chime sound missing: $SOUND"; exit 1; }

outputs() { pactl list sinks short 2>/dev/null | cut -f2; }
for attempt in $(seq 60); do            # the outputs appear a moment after the sound system starts
    [ -n "$(outputs)" ] && break
    sleep 0.5
done
sleep 1.5                               # let a second output (HDMI) finish appearing
found=$(outputs)
[ -n "$found" ] || { echo "no sound output appeared"; exit 1; }
for sink in $found; do
    paplay --device="$sink" "$SOUND" &
done
wait
echo "chime played on: $(echo $found | tr '\n' ' ')"
