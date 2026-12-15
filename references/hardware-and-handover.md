# Hardware, sound, power, remote support and handover

## Heat (measure, don't guess)

`sudo bash heat_test.sh 180` runs 4 busy threads and prints temperature, fan, clock and watts every 10 s.
`TA0V` in `sensors` is the Mac mini's air-intake sensor. Add the destination room's extra degrees to what you
measure.

Late-2014 Mac mini, i5-4308U, measured in a 27 °C room:

| Setup | Full load |
|---|---|
| Stock (firmware power limit 100 W, SMC fan) | 83–84 °C, fan already at max 4,800 RPM, 3.3 GHz |
| + `kids-pc-power-cap` (PL1 20 W, PL2 28 W) | 71–72 °C, 3.0 GHz (−9 %), 19 W |

For a 36 °C room that predicts about 82 °C instead of about 94 °C.

Files in `config/`:
- `mbpfan.conf`: the fan rises from 50 °C and is flat out by 72 °C (`sudo apt install mbpfan`; needs the
  `applesmc` driver, so Intel Macs only. Check `/sys/devices/platform/applesmc.768/fan1_input` moves).
- `kids-pc-power-cap` + `kids-pc-power-cap.service`: power limits re-applied at every boot.
- `thermal-conf.xml` → `/etc/thermald/`: passive trip at 88 °C (RAPL, then clock). `thermald` is installed
  and enabled on Mint 22 by default; the file loads even when it runs `--adaptive`
  (`journalctl -u thermald` shows "Using config file").
- `90-kids-pc.conf` → `/etc/sysctl.d/`: `vm.swappiness=10`.

Before you start, sweep for leftover test processes: they caused the original 90 °C.

## Picture: one size on any TV (display lock)

A TV PC that goes to a family must send the same picture to whatever TV it meets. Left alone, Linux picks
the TV's "best" size, and three things go wrong:
- a 4K TV may offer 4096x2160, wider than its own panel, and the desktop spills past the edges;
- at any size other than the one the desktop was built for, Nemo re-flows the tiles away from their boxes
  and saves the new places;
- if the TV is not detected when the PC starts (a slow smart TV, standby, a cable that does not pass the
  "TV present" signal), X starts with no output and Cinnamon starts broken ("primaryMonitor is undefined"
  in `~/.xsession-errors`). It does not recover when the TV appears.

`sudo bash install_display_lock.sh [1080p|720p] [connector]` fixes all three. Run it next to `make_edid.py`;
the defaults are 1080p on `HDMI-A-2`, `--undo` removes it, and it takes effect at the next start.
- `make_edid.py` writes a display profile (EDID) with exactly one size at 60 Hz and stereo sound to
  `/lib/firmware/edid/kids-display.bin`.
- `/etc/default/grub.d/60-kids-display.cfg` adds
  `drm.edid_firmware=<connector>:edid/kids-display.bin video=<connector>:1920x1080@60D`. The first parameter
  makes every layer see a screen with one size: the boot splash, X, the desktop, the Display settings
  panel. The `D` forces the port on, so picture and sound are sent whether or not a TV was detected.
- The same file sets `GRUB_RECORDFAIL_TIMEOUT=0`. Without it, every start after a power cut or a
  switched-off start waits 30 seconds at a boot menu nobody can see.

Find the connector while a TV is plugged in:
`for c in /sys/class/drm/card*-*; do echo "$c $(cat $c/status)"; done`.

Choose the size from the PC's limits, not from the TV's label:
- **1080p at 60 Hz is the default.** Every HD and 4K TV takes it, and a 4K panel shows it with each pixel
  doubled. Read the PC's own limit in `/var/log/Xorg.0.log` ("HDMI max TMDS frequency"): 300000 kHz means
  4K only at 30 Hz. That makes the pointer and games sluggish, runs 3D games hot, and leaves games with
  fixed-size windows at a quarter of their size.
- 720p is the lightest signal, but fixed 1024x768 game windows no longer fit. Use it only with `SCALE = 2/3`
  in `simple_desktop.py` and the text scaling factor, panel, dock, cursor and menu sizes scaled to match.

Check after the restart:
- `cat /proc/cmdline` carries both parameters, and `journalctl -b -k | grep forcing` names the connector;
- `sudo grep -A1 'recordfail}" = 1' /boot/grub/grub.cfg` shows `set timeout=0`;
- `xrandr --query` (as the child, `DISPLAY=:0`) lists one size only;
- `grep -E "eld_valid|monitor_name" /proc/asound/card*/eld*` shows `eld_valid 1` with the profile's name;
- `pactl get-default-sink` is the HDMI sink. A sink that is new starts at 40 % volume. Set it to 100 %
  (`pactl set-sink-volume <hdmi sink> 100%`), wait a few seconds for WirePlumber to save it before any
  restart, and let the TV remote set the loudness;
- if someone changed the resolution by hand earlier, delete `~/.config/cinnamon-monitors.xml` and re-run
  `simple_desktop.py` to put the tiles back. A child can still drag a tile; the same re-run repairs that;
- `sudo kids-pc-check` reports the lock under "Display".

Prove the forced port without unplugging anything, on a spare, empty connector (as root):
`cat kids-display.bin > /sys/kernel/debug/dri/<n>/<spare>/edid_override`, then
`echo on-digital > /sys/class/drm/card<n>-<spare>/status`. It must read `connected` with one mode, and the
desktop gains a second screen. Undo with `echo detect > .../status` and
`printf reset > .../edid_override`. The profile alone is not enough: on kernel 7.0 an empty port with only
the profile stays `disconnected`.

Limits: with the port forced on, the built-in speaker is never the fallback, and a second screen on another
port becomes an extended desktop. `edid-decode --check` reports one failure on purpose (no 640x480 fallback).

## When the family says "nothing came on the TV"

The journal keeps every start. `Xorg.0.log.old` and `.xsession-errors.old` keep only the start before the
current one, so copy those two aside before you restart the PC. Read them before changing anything:
- `sudo journalctl --list-boots`: how many starts there were and how long each lasted. Many short ones
  mean they gave up before the desktop came.
- `sudo grep -a -E "Output .* (connected|disconnected)" /var/log/Xorg.0.log.old`: whether any TV was seen
  when X started on the previous boot.
- Per boot, `sudo journalctl -b <n> -k | grep -E "i915drmfb|HPD interrupt storm"`: the time of the first
  line is when a screen was first detected. A storm means the "TV present" signal was flapping, which points
  at the cable or how it was seated.
- `~/.xsession-errors.old`: "primaryMonitor is undefined" means the desktop started with no screen.
- Time to a visible desktop: the gap between "About to start Cinnamon" and "Cinnamon started at" in
  `~/.xsession-errors`. `systemd-analyze` does not include it. On the reference build it was 80 s of black
  while a service kept the data disk busy; see what holds the disk with
  `journalctl -b | grep -E "timed out|Activating|activated"`. After the fix the desktop shows about 45 s
  after Linux starts, so about a minute after the power switch (the firmware and the boot menu take another
  10 to 15 s). The honest measure is a stopwatch from the power button to the tiles, on a cold start,
  three times: it includes the firmware, the boot menu and the kernel, which no log line covers.

## A start the family can see and hear

Between the boot logo and the desktop the TV is black for about half a minute, and a family takes a black TV
for a dead computer and switches it off. `sudo bash install_start_show.sh` fills that time. Run it from
`scripts/` with `config/` beside it; if the child's login is not `user`, the variable goes after `sudo`:
`sudo KIDS_USER=<login> bash install_start_show.sh`. `--undo` removes everything.

- **Animation** (`start_animation.py` → `/usr/local/bin/kids-start-animation`): a penguin and a chick walk
  towards a flag, pacing themselves by `EXPECTED_SECONDS` in `start_scene.py`, among a rocket, balloons,
  butterflies and twinkling stars. lightdm starts it with `display-setup-script` as soon as the X server is
  up, about 10 s after Linux starts, and it leaves when the desktop lists its first window. It never stays
  longer than 120 s, and the launcher adds an outside limit of 150 s. It shows once per start of the PC:
  after a logout lightdm runs the same script for the login screen, which must not be covered. The
  pictures are drawn once by `make_start_art.py` from the colour emoji font.
- **Still picture** (`start_picture.py`): shown instead if the animation ends with any error.
- **Chime** (`start_chime.sh`, user unit `kids-start-chime.service`): plays on every sound output, the PC's
  own speaker and the HDMI TV, 15 to 20 s after Linux starts. It tells the family the PC is on even if the TV
  shows nothing, and proves the TV's sound. It runs in the child's session only (`ConditionUser=`).

Set `EXPECTED_SECONDS` in `start_scene.py` to how long the animation runs on this PC: the time from
power-on to a visible desktop, less the time before it appears. `watch_start.py` (below) prints when it
begins and ends. Change the wording in `make_start_art.py` and `make_start_picture.py`. Then run the
installer again.

Check it on a real restart, not by eye alone. Restart the PC and, as soon as SSH answers, run
`sudo python3 watch_start.py [child's login]`. It samples the screen three times a second and reports in
how many samples the picture had moved and the longest pause. On the reference build the picture moved
in 83 of 88 samples and the longest pause was about 2 s. An empty `/run/kids-start.log` means neither
program reported a problem, and `sudo journalctl -b -t kids-start-chime` shows which outputs the chime
played on.

On Cinnamon the finished desktop covers the animation at the moment it is ready, so the ending drawn in
`start_scene.py` (the dash to the flag and the party) is only seen on desktops that do not do that.

An Intel Mac also has its own firmware chime. Its volume lives in the NVRAM variable `SystemAudioVolume`,
which carries an Apple attribute bit that Linux's efivarfs refuses to write, so leave it alone.

## HDMI sound out of the box (PipeWire + WirePlumber 0.4)

With the display lock above, the HDMI sink exists from power-on and step 3 no longer applies; steps 1, 2
and 4 still do.

1. Check the version: `wireplumber --version` (Mint 22 ships 0.4). For 0.4, copy `config/51-prefer-hdmi.lua`
   to `~/.config/wireplumber/main.lua.d/`. It sets priority 2000 on every sink whose name matches
   `alsa_output.*hdmi*` (a glob; check `pactl list sinks short` once a TV is attached). For 0.5+, put the same
   rule in `~/.config/wireplumber/wireplumber.conf.d/51-prefer-hdmi.conf`:
   `monitor.alsa.rules = [ { matches = [ { node.name = "~alsa_output.*hdmi.*" } ]
   actions = { update-props = { priority.session = 2000, priority.driver = 2000 } } } ]`
   (in 0.5, `~` makes it a regex).
2. Check the built-in speaker is unmuted, at about 70 %, as the fallback.
3. With no TV, or a monitor without speakers, the HDMI card shows profile `off`. That is correct: WirePlumber
   picks the HDMI profile when a TV with audio appears. **Do not test by forcing the profile.** If you did,
   delete `~/.local/state/wireplumber/default-profile` and run `systemctl --user restart wireplumber`.
4. The real test is the first time it is on the TV: play a video. If the picture's edges are cut off, set the
   TV's picture size to "Just Scan" or "Screen Fit".

## Power cuts

`kids-pc-power-on-after-cut.service` clears bit 0 of register `0xA4` on the LPC bridge (`setpci -s 0:1f.0`)
at every boot, so an Intel Mac mini switches itself back on when power returns. Read it back to confirm it
went from `09` to `08`. Other PCs: set "Restore on AC power loss" in the BIOS.

## Input devices

- Check what is really paired: `bluetoothctl devices Paired` and `bluetoothctl info <MAC>` (Paired, Bonded
  and Trusted must all be yes), plus `/proc/bus/input/devices`.
- A 2.4 GHz USB receiver needs no pairing; tell the family it must stay plugged in.
- `AutoEnable=true` in `/etc/bluetooth/main.conf`.

## Startup trimming

Hide what children never need with `~/.config/autostart/<name>.desktop` containing `Hidden=true`:
KDE Connect, Warpinator, sticky notes, the welcome screen, geoclue demo, the Evolution alarm, nvidia-prime,
Touchégg (no touchpad), and System Reports.

Disable unused services: ModemManager, casper-md5check, kerneloops, openvpn, touchegg. Boot was 17 s.

## Remote support from anywhere (Tailscale)

1. Install from Tailscale's apt repository. Then
   `sudo tailscale up --accept-dns=false --hostname=<name>`. Without `--accept-dns=false`, MagicDNS replaces
   the family DNS filter.
2. The parent opens the login link and **checks it is the same account their own devices use**
   (`tailscale status --json` → `User[...].LoginName` on both ends).
3. In the admin console, Machines → the PC → **Disable key expiry**. Otherwise it drops off after 180 days and
   only someone at the PC can sign it in again.
4. `bash support_setup.sh "<your public key>"` creates the `support` login:
   - key only, password locked;
   - hidden from the login screen;
   - password-free sudo;
   - SSH set to keys only, root refused.
   Reach the child's session with `sudo -u <child> env DISPLAY=:0 XAUTHORITY=/home/<child>/.Xauthority ...`.
5. It only works while the PC has internet at the destination: save their Wi-Fi before it leaves (handover
   checklist, step 3).

## Handover checklist

1. **Parent's password:** if nobody knows the child account's password, the parent sets a new one by typing
   it themselves (`ssh -t support@<pc> sudo passwd <child>`). Never see or set it for them. Check
   `~/.local/share/keyrings` is empty, or the old keyring will ask for the old password.
2. **Accounts:** sign out of anything opened during setup. Zoom has no saved account when
   `grep userEmailAddress ~/.config/zoomus.conf` shows nothing after the `=`. Check the browser for saved
   logins.
3. **Wi-Fi at the new home.** Decide this before the lock-down. Copy the skill's `scripts/` and `config/`
   folders to the PC side by side (`<folder>` below).

   | You know | Do |
   |---|---|
   | The family's Wi-Fi name, and someone who knows its password can type | A person runs `ssh -t support@<pc> 'cd <folder>/scripts && sudo bash add_destination_wifi.sh "<Wi-Fi name>"'` in their own terminal and types the password twice at the hidden prompt. The builder typing while the family dictates is fine; the agent never sees or types it. Keep the single quotes: without them ssh splits a name that has a space. Add `--hidden` after the name for a hidden network. A saved Wi-Fi need not be in range, so the PC joins by itself the first time it is switched on there. A wrong name or password shows only there, so have the name read back letter by letter, capitals included. Check: `nmcli -g connection.autoconnect connection show "<Wi-Fi name>"` says `yes`. |
   | Nothing | The family joins from the Wi-Fi icon in the tray (it is in the printed guide), and remote support starts only after that. Check the child's desktop may save a Wi-Fi without a password prompt: `sudo pkcheck --action-id org.freedesktop.NetworkManager.settings.modify.system --process <pid of cinnamon>` must exit 0. It does while the child's account is in the `sudo` group, so leave it there. |

   The builder's own Wi-Fi, and its password, must not travel with the PC:
   - **PC with Ethernet, or with another saved network in range:** `sudo nmcli connection delete "<saved name>"`
     after lock-down step 6 (the password check there needs the profile).
   - **Wi-Fi-only PC: do not delete it by hand.** It is the only uplink; deleting it ends LAN and Tailscale
     access together, mid-lock-down. Run `sudo bash install_forget_wifi.sh "<saved name>"` instead (names:
     `nmcli connection show`). The PC stays online until it leaves. From then on, 10 minutes after each
     boot, it scans three times, 2 minutes apart: setup Wi-Fi in range, it does nothing; other networks in
     range but not the setup one on all three scans, it deletes the saved profile and password and
     removes its own job; no network seen at all, it does nothing. `--undo` removes the job.
     Tell the builder the limit: the password stays on the PC's own disk, though in no restore point, until
     that first boot away from home. It stays for good if the new home shows no other network at all, or a
     network with the same name.
4. **Lock-down**, in this order, from the `support` login. First prove that login: a second
   `ssh support@<pc> sudo -n true` must work. Keep one session open until step 2 is proven. Tell the builder
   what stays by design: the `support` login with its own sudo rule, and Tailscale.
   1. `sudo rm /etc/sudoers.d/90-setup && sudo visudo -c`. Only the setup rule goes. `91-support` stays: it
      is the remote-support login, not setup access.
   2. `sudo rm /home/<child>/.ssh/authorized_keys`, set `AllowUsers support` in
      `/etc/ssh/sshd_config.d/50-kids-pc.conf`, then `sudo sshd -t && sudo systemctl reload ssh`. Prove a new
      `support` login opens and `ssh <child>@<pc>` is refused.
   3. Wi-Fi as decided in step 3, then `sudo python3 timeshift_exclude_wifi.py` (the forget installer has
      already run it). It leaves saved Wi-Fi out of every snapshot from now on, so no snapshot holds a Wi-Fi
      password and a later restore leaves the family's Wi-Fi alone. On Mint 22 the profiles are
      `/etc/netplan/90-NM-<uuid>.yaml`, not `/etc/NetworkManager/system-connections`.
   4. The daily work backup copies the child's home: `sudo rm -rf /media/Media/Backups/kids-work/*/.ssh`
      (new backups skip `.ssh/`).
   5. `sudo timeshift --delete-all --scripted`, then
      `sudo timeshift --create --comments "Handover" --scripted` (about 15 minutes for 37 GB; from the
      support login it ends with a harmless GDBus Notifications error). Every older snapshot holds the
      setup rule and the Wi-Fi password. The fresh one is the baseline for remote fixes; keep it. If the
      create crashes (see traps.md), delete the partial snapshot folder and run it again before you log out.
   6. Verify inside the new snapshot, `S=<snapshot disk>/timeshift/snapshots/<name>/localhost`:
      - `sudo ls $S/etc/sudoers.d` has `91-support` and no `90-setup`;
      - `sudo ls $S/etc/netplan $S/etc/NetworkManager/system-connections` shows no Wi-Fi profile;
      - no file holds the builder's Wi-Fi password, checked without printing it:
        `sudo bash -c 'p=$(nmcli --escape no -s -g 802-11-wireless-security.psk connection show "$0") && [ -n "$p" ] && grep -rIlF -- "$p" "$1/etc" "$1/var/lib/NetworkManager" | wc -l' "<saved name>" "$S"`
        prints 0. No output at all means the saved name was not found: correct it and run it again;
      - `sudo cat /var/log/kids-pc-check.txt` still says ALL OK.
5. **Printed guide:** `scripts/guide/`. Put a screenshot of the finished desktop (`desktop.png`), the dock
   (`dock.png`) and the start-up animation (`starting.png`, saved by
   `sudo python3 watch_start.py <login> starting.png` during a restart) next to `build_guide.py`, edit
   `guide_template.md`, run `python build_guide.py`; it uses the pro-pdf renderer (Chromium) and must fit one
   A4 page. It covers:
   - switching on, in order, with what they will see and hear, and the mouse receiver;
   - the red dot and the STOP sign;
   - volume on the TV remote;
   - switching off and power cuts;
   - Wi-Fi, hot weather, and a what-to-try table (no picture with and without the chime are two rows).
6. **Picture and cable:** the display lock is installed and checked (section above), the time from
   power-on to a visible desktop is measured and written in the guide, and the HDMI cable that works at
   the build place travels with the PC. Give the family the order: TV on and on the right HDMI input,
   cable in, mouse receiver in, power last, then wait a full minute without pressing the power button.
   Tell them what they will notice, counted from the power switch: the animation and the chime after
   about half a minute, the desktop after about a minute. The guide says the same.
