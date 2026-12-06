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

## HDMI sound out of the box (PipeWire + WirePlumber 0.4)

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
5. It only works while the PC has internet at the destination: save their Wi-Fi first.

## Handover checklist

1. **Parent's password:** if nobody knows the child account's password, the parent sets a new one by typing
   it themselves (`ssh -t support@<pc> sudo passwd <child>`). Never see or set it for them. Check
   `~/.local/share/keyrings` is empty, or the old keyring will ask for the old password.
2. **Their Wi-Fi saved;** sign out of any accounts opened during setup (Zoom, browsers).
3. **Lock-down**, in this order:
   1. Delete `/etc/sudoers.d/90-setup`.
   2. Remove the setup key from the child's `authorized_keys` and drop the child from `AllowUsers`.
   3. Remove the setup Wi-Fi network (this cuts LAN access; Tailscale stays).
   4. Delete **all** older Timeshift snapshots (they still contain both), then take a fresh one. That fresh
      snapshot is the new baseline for remote fixes; keep it.
4. **Printed guide:** `scripts/guide/`. Put a screenshot of the finished desktop (`desktop.png`) and the dock
   (`dock.png`) next to `build_guide.py`, edit `guide_template.md`, run `python build_guide.py`; it uses the
   pro-pdf renderer (Chromium) and must fit one A4 page. It covers:
   - switching on (the round button on the back) and the mouse receiver;
   - the red dot and the STOP sign;
   - volume on the TV remote;
   - switching off and power cuts;
   - Wi-Fi, hot weather, and a what-to-try table.
