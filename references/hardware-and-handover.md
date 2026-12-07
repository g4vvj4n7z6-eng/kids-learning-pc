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
5. **Printed guide:** `scripts/guide/`. Put a screenshot of the finished desktop (`desktop.png`) and the dock
   (`dock.png`) next to `build_guide.py`, edit `guide_template.md`, run `python build_guide.py`; it uses the
   pro-pdf renderer (Chromium) and must fit one A4 page. It covers:
   - switching on (the round button on the back) and the mouse receiver;
   - the red dot and the STOP sign;
   - volume on the TV remote;
   - switching off and power cuts;
   - Wi-Fi, hot weather, and a what-to-try table.
