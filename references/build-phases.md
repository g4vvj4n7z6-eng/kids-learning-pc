# Build phases

Paths assume the defaults the scripts use: the child logs in as `user`, the big data disk is mounted at
`/media/Media`, and the scripts are copied to `~/setup` on the kids' PC. Change them in one place if yours
differ. Take a Timeshift snapshot at the end of every phase:
`sudo timeshift --create --comments "<phase>" --scripted`. Timeshift covers the system disk only, not the
library and videos on the data disk.

## 1. Install and access

1. Install Linux Mint 22 Cinnamon on the SSD (system and apt apps). Auto-login for the
   child's account, no screen lock, no sleep. Set the time zone.
2. **Data disk:** if the second disk still has macOS (HFS+/APFS/CoreStorage), ask before wiping it. Format ext4,
   mount it by UUID at `/media/Media` with `nofail` in `/etc/fstab` (a dead disk must not stop the boot). It
   holds the Flatpak "media" installation, the library, the lessons and the Timeshift snapshots.
3. **Wi-Fi chip:** `lspci -nnk | grep -iA3 net`. Broadcom BCM43xx (most Intel Macs) needs
   `broadcom-sta-dkms`, fetched once over a cable or a phone tether.
4. **Input devices:** pair and trust the Bluetooth keyboard now (`bluetoothctl` → `pair`, `trust`,
   `connect`), with `AutoEnable=true` in `/etc/bluetooth/main.conf`. Auto-login means no one types at a login
   screen. Note which devices use a USB receiver instead.
5. For the setup period: SSH key login plus a temporary `/etc/sudoers.d/90-setup` with
   `<child-user> ALL=(ALL) NOPASSWD:ALL`, so the agent can work. It is removed at handover (phase 9).
6. Second Flatpak installation on the data disk, so hundreds of apps don't fill a small SSD: copy
   `config/media.conf` to `/etc/flatpak/installations.d/`, then
   `sudo flatpak --installation=media remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo`.
   Install with `install_flatpaks.sh LIST` (strip Windows `\r` from lists first).

## 2. Learning menu

1. On the admin PC: `python menu_data/build_menu_data.py`. It merges `menu_data/sources/*.json` into
   `games.json` and writes `install_apt.txt` and `install_flatpak.txt`:
   - `legacy.json`: hand-made entries and command launchers;
   - `gcompris.json`: all GCompris activities, sorted into folders;
   - `phet.json`: offline PhET simulations;
   - the curated Flathub and apt lists;
   - `overrides.json`: drops, renames, force-close marks.
2. Install: `xargs sudo apt-get install -y < install_apt.txt`; then the Flatpaks with `install_flatpaks.sh`.
3. Copy `kids.example.json` to `kids.json` with the children's names and ages (`Y` younger, `O` older,
   `B` both). Copy `scripts/` to `~/setup` and run `python3 learning_menus.py`. It writes one `lg-*.desktop`
   per entry, already routed through `lg-run`, plus the menu folders. Entries whose program is missing are
   skipped and listed. Run `python3 check_menus.py` to confirm every entry resolves.
4. Each child needs the right share of entries. Ask the parent, then drop or add in `overrides.json` and
   rebuild. Never hand-edit `games.json`.

## 3. Offline library and lessons

1. `sudo bash library_setup.sh` installs kiwix-serve as `kiwix-library.service` on 127.0.0.1:8090, using
   `config/kiwix-library-refresh` and `config/kiwix-library.service` (keep `config/` beside `scripts/`). The
   first start reads every book and can take many minutes: follow it with `journalctl -fu kiwix-library`.
2. Download ZIMs with aria2 from the `.meta4` links (checksums included):
   `aria2c -i urls.txt -d /media/Media/Library/zim -c -j 2 --async-dns=false`. Then run
   `sudo kiwix-library-refresh` and `python3 verify_zims.py`.
3. Menu entries open a book with `library-open <name-prefix>` (`library_open.py`, installed to
   `/usr/local/bin/library-open`). ZIM file names carry dates, so it matches by prefix.
4. Lesson videos: only the child's **own board, class and medium**, and only Creative-Commons content (see
   content.md). `DIKSHA_STATE=<state> DIKSHA_MEDIUM=<medium> diksha_dl.py "Class N"` fetches DIKSHA (India)
   items whose licence is CC on both DIKSHA and YouTube. The state name is the one DIKSHA's board filter shows
   as "State (<name>)"; put the same name in `kids.json` → `state` so the menu's lesson links match. `lesson_page.py FOLDER TITLE` builds a clickable offline index page per folder.

## 4. Safety

- `sudo bash family_filter.sh` sends all DNS to CleanBrowsing Family over DNS-over-TLS and locks Firefox
  DoH off by policy (`--undo` reverts).
- `sudo bash block_game_chat.sh` blocks online game lobbies and chat hosts in `/etc/hosts`.
- Remove Mint's Matrix chat web app (`mintchat`) and Hypnotix (unfiltered IPTV). Pin them out:
  `/etc/apt/preferences.d/` with `Pin-Priority: -1`.
- Luanti/Minetest: empty `serverlist_url`, server-list hosts blocked. Offline worlds only.

## 5. Child-proofing

1. `sudo install -m 755 one_game.py /usr/local/bin/lg-run`. Run `python3 test_one_game.py` from `tests/`.
   - Games run one at a time; a second game gets a friendly "X is still open" box.
   - Nothing starts twice; a double-click within 10 s is ignored.
   - Full-screen windows are put back in a window so the red dot shows.
   - A game whose windows are gone for 12 s, or that never shows one in 150 s, is ended.
   - Games get `oom_score_adj` 500, so the memory guard picks them first.
2. Mark games that ignore the red dot in `overrides.json` → `force_close` (only games that save nothing).
   lg-run strips `WM_DELETE_WINDOW`, so the window manager kills them on the red dot.
3. `python3 guard_system_apps.py` routes Mint's own menu apps through lg-run as tools (`X-LG-NotGame`).
   Files still open by double-click, because `%U` is passed through.
4. `python3 stop_button.py` adds a red STOP sign to the dock (`lg-run --stop`); tested on frozen games.
5. `bash quit_when_closed.sh /usr/share/applications/Zoom.desktop zoom Zoom zoom-client` for tray apps.
6. Memory guard: `sudo apt install earlyoom`, copy `config/earlyoom` to `/etc/default/`, restart.

### Extras (all advisory or background; nothing locks the children out)

`bash install_extras.sh` (with `--undo` to remove them) installs six extras:
- **Daily backup of the children's work**
  - `kids_work_backup.sh`, run by `kids-work-backup.timer`.
  - It copies the child's home to `/media/Media/Backups/kids-work/<date>` and keeps 14 days. Unchanged files are
    hard links, so each extra day costs almost nothing.
  - Downloaded content and caches are left out (`config/backup-exclude.txt`). On the reference build this was
    1.3 GB in 23 s.
  - Timeshift leaves `/home` out, so without this nothing the children make is backed up.
- **Daily safety self-check**
  - `kids_pc_check.py`, run by `kids-pc-check.timer`, 5 minutes after boot and then daily.
  - It checks the family DNS, the hosts block, the Firefox lock and ad blocker, and that every launcher goes
    through lg-run.
  - It also checks the services and boot-time fixes, the power cap, temperature, free space and SMART, the age
    of the last backup, the removed apps, and that SSH accepts keys only.
  - Read it remotely with `cat /var/log/kids-pc-check.txt`.
- **Ad-free learning sites:** uBlock Origin is force-installed through the Firefox policy
  (`ExtensionSettings`). Firefox installs it on its next start while online.
- **Break and bedtime reminders**
  - `kids_reminders.py`, autostarted in the child's session; settings in `/etc/kids-pc/reminders.json`.
  - After 45 min of continuous use it speaks and shows "Time for a short break!".
  - It gives a "bedtime in 15 minutes" warning, a bedtime message, then a reminder every 30 min if someone is
    still using the computer.
  - It only reminds; nothing closes. Set `"bedtime": ""` for break reminders only (no bedtime messages).
- **Message to the screen:** `kids-say "Dinner in 5 minutes"` shows a big message and reads it aloud. Run it from
  the support login; it switches to the child's session by itself.
- **Spoken launch:** lg-run says "Opening <name>" through `kids-speak` (an Indian-English flite voice if
  installed, otherwise speech-dispatcher). `LG_QUIET=1` silences it, and the hang test sets that.

## 6. Hang test (mandatory)

`python3 hang_test.py OUT 3` opens and closes every menu entry and desktop tile:
- three hidden Xvfb screens, each with its own D-Bus, sound off;
- it waits for a window, closes it the normal way, and repeats the close for splash screens;
- it presses Return for "are you sure?".

Library and lesson pages are checked over HTTP and by file. Then:
1. Retest the failures one at a time with `LG_VIA_LAUNCHER=1 LG_FILES=list.txt python3 hang_test.py OUT 1`.
   Load from parallel tests causes false failures.
2. Fix (force-close mark, config) or drop each remaining failure.
3. **Sweep for leftovers** (see traps.md).

About 900 programs take about an hour on a 4-thread CPU.

## 7. Desktop and menu look

- `light_menu.sh`: a light, large main menu (Cinnamon's dark defaults leak through some themes). Then
  `wide_menu_patch.sh`, with apt hook `config/99-wide-menu`, lifts Cinnamon's 900 px menu cap.
- `simple_desktop.py`: subject boxes drawn on the wallpaper, up to 8 rows of icons per column, every icon
  renamed to say what it does. Items are launcher-library names or `lg:<menu name>`. With the children's
  names visible only if the parent wants that; none on a PC that will change hands.
- `screentime/`: a weekly counter on the desktop plus an iPhone-style report. It counts only real input
  (XInput2) or media playing.
- Restart Cinnamon (`gdbus call --session --dest org.Cinnamon --object-path /org/Cinnamon --method
  org.Cinnamon.RestartCinnamon false`) so the live desktop loads menu changes. Ask first; it blinks the
  child's screen.

## 8. Hardware

See hardware-and-handover.md: fan curve, power cap, thermal safety net, the display lock (one picture size
on any TV, HDMI port forced on), the start-up animation and chime, HDMI sound, power-on after power cut,
disks, Bluetooth. Measure the time from power-on to a visible desktop.

## 9. Remote support and handover

See hardware-and-handover.md: Tailscale, the support login, the parent's password, the lock-down, and the
one-page printed guide.
