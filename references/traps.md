# Traps (each one cost real time on a real build)

## Testing without hurting the child's session

| Trap | Fix |
|---|---|
| Launch tests on `:0` | Hidden `Xvfb :91..` screens + metacity. `hang_test.py` and `run_offscreen.sh` do this. |
| Hidden screen on the child's **real** session bus | Apps reach the real desktop: `cinnamon-dbus-command ToggleKeyboard` opened the on-screen keyboard (icons shifted), and a crashing Flatpak's portal showed an "Open With ErrorLog.txt" box on the child's screen. Give each hidden screen its own `dbus-daemon` (hang_test.py default). |
| `dbus-run-session` breaks some Flatpaks (document-portal fuse error) | They look broken when they are not. Retest those with the shared bus only if you must, and watch `:0` passively. |
| Test games left running | `critter` and `etw` ate 2 of 4 cores for 11 h. Two `gravitywars` ran headless at 85 % CPU each and pushed the CPU to 90 °C. **Gravity Wars is setgid `games`, so `/proc/PID/environ` is unreadable and a DISPLAY-based sweep misses it.** Sweep with `ps -eo pid,ni,args \| awk '$2==15'` (tests run at nice 15) AND by DISPLAY. |
| `pkill -f X` or `pgrep -f X` inside `ssh 'host' '...'` | The pattern is in the SSH shell's own command line, so it kills your session (exit 255). Use `pgrep -f '[X]...'` or put the commands in a script file. |
| Never `flatpak kill` every instance | The child may have one open. Diff `flatpak ps` before and after and kill only yours. |
| Off-screen screenshot looks right, the real screen doesn't | The off-screen test starts a fresh Cinnamon; the live one has not loaded the change. Grab `:0` passively (`PIL.ImageGrab.grab(xdisplay=":0")`, `XAUTHORITY=~/.Xauthority`) before saying how it looks. |
| A memory-guard test fills swap | The child's apps get swapped out. Afterwards run `sudo swapoff -a && sudo swapon -a`. |
| Timeouts of 20 s | GCompris needs ~18 s on first start; Stellarium has a splash screen and then a main window. Close in rounds. |

## Child-proofing

| Trap | Fix |
|---|---|
| Double-click = two copies | Two GCompris froze together on the splash screen. lg-run refuses a repeat within 10 s and keeps one game at a time. |
| Games ignore the red dot (`WM_DELETE_WINDOW`) | 18 of 1,100 did, many SDL1 games ignore SIGTERM too (Air Hockey/TuxPuck). Mark them `force_close`; lg-run strips the protocol so the WM kills the client. Never for apps that save data (Anki, BlueJ): drop those instead. |
| Full-screen games | No title bar, no red dot. lg-run's watcher un-full-screens and maximizes them. Do not set games to full-screen on purpose. |
| Flatpak windows report a sandbox PID (`_NET_WM_PID` = 2) | Find the real owner with the X-Resource extension (`python3-xlib`, `res_query_client_ids`), as lg-run does. |
| Tray apps keep running (Zoom ~1 GB) | `X-LG-QuitWhenClosed` + `quit_when_closed.sh`; block their own autostart with `Hidden=true` files. |
| A game that never opens a window keeps running | lg-run ends it after 150 s, but drop it: Gravity Wars, KBall and Pfeilspiel never showed a reliable window. |
| `apt remove` of a library pulls games with it | `libglut3.12` removal took raincat and stormbaancoureur. Always `apt-get remove -s` first. |

## Menu and desktop

| Trap | Fix |
|---|---|
| `&` in a folder name in the `.menu` XML | Cinnamon drops ALL the custom folders. Escape it (learning_menus.py does). |
| KDE `Exec=... -qwindowtitle %c` | `%c` must become the title, or Step opens a file called "step". |
| Cinnamon main menu is dark or unreadable on some themes | Cinnamon 6.6 uses `appmenu-*` classes that the theme lacks; `light_menu.sh` adds a light theme layer. |
| Cinnamon menu never wider than 900 px | `POPUP_MAX_WIDTH` in applet.js; `wide_menu_patch.sh` keeps a patched user copy, re-checked by an apt hook. Takes effect only after a Cinnamon restart. |
| Dock (plank) pushes windows near the bottom up | Its strut reserves the bottom; place the screen-time widget above it. |
| `scp file "host:/path/With Space/"` | SFTP mode makes a folder literally named `With\ Space`. Use `ssh host 'cat > "/path/With Space/f"' < f`. |
| CRLF in an id list written on Windows | Every `flatpak install` fails "Invalid id". `sed -i 's/\r$//'` first. |
| Editing scripts with Python on Windows (`Path.write_text`) | It writes CRLF; a script with a CRLF shebang fails with "No such file or directory". Git Bash's `grep $'\r'` does not see the CR. Convert with bytes (`b.replace(b"\r\n", b"\n")`) and keep `* text=auto eol=lf` in `.gitattributes`. |

## Content

| Trap | Fix |
|---|---|
| Curriculum from the wrong board | A 13-year-old on a state board got 170 GB of CBSE (NCERT) videos and Khan Academy; all removed. Ask the board first. |
| YouTube licence | Download only items whose licence is CC on both DIKSHA and YouTube; about a third fail. |
| `kiwix-manage` stores relative paths | Build `library.xml` in the library's own folder (`kiwix-library-refresh` does). |
| Rebuilding the library catalogue at every start | Reading 65 collections from a hard disk took over 90 s: the service hit its time limit, restarted in a loop, and starved the desktop of the disk (80 s of black after power-on). `kiwix-library-refresh` now rebuilds only when books were added or removed, and the service runs with idle disk priority and a 45-minute limit. |
| aria2 stalls on DNS mid-download | `--async-dns=false`, resume with `-c`. Overlapping Gutenberg sets (lcc-f is inside lcc-cdef): skip duplicates. |
| SuperTuxKart with all add-on karts | OOM-kill at 7 GB on 8 GB RAM; keep about 40 karts. |
| Gaia Sky texture packs in `dataFiles` | Crash at start; leave them out. |
| A Flathub sweep re-adds apps you removed | Keep removals in `overrides.json` → `drop`, and reinstall nothing it lists. |

## Hardware, sound, remote

| Trap | Fix |
|---|---|
| "Tested" HDMI sound with `pactl set-card-profile` | WirePlumber stores `default-profile` = off and never switches HDMI on for the TV. Delete `~/.local/state/wireplumber/default-profile`, restart wireplumber. |
| Built-in speaker muted at 0 % | Check `pactl list sinks`; unmute at 70 %. |
| HDMI loses to the analog speaker | `config/51-prefer-hdmi.lua` raises HDMI nodes to priority 2000 (analog ~1009). |
| Mac mini firmware power limit 100 W | Full turbo until 100 °C. Cap with `config/kids-pc-power-cap` (20 W sustained, 28 W bursts). |
| The parent's description of the devices is wrong | "Wireless keyboard + Bluetooth mouse" was a Bluetooth keyboard + 2.4 GHz USB-receiver mouse; the Bluetooth mouse was never paired. Check `bluetoothctl info` (Paired vs Trusted) and `/proc/bus/input/devices`. |
| Tailscale approved in the wrong account | The browser was signed in to another identity (Apple ID vs GitHub), so a separate tailnet. Compare `tailscale status --json` LoginName on both ends. |
| `tailscale up` with defaults | MagicDNS replaces the family DNS filter. Always `--accept-dns=false`. Disable key expiry for the device, or it drops off after 180 days. |
| SSH password logins still on | On a strange network anyone can guess. `config/50-kids-pc.conf`: keys only. |
| Old Timeshift snapshots at handover | They contain the setup sudo file and the Wi-Fi passwords. Delete them all after the lock-down, then take a fresh one. |
| Deleting the builder's Wi-Fi from a Wi-Fi-only PC at lock-down | It is the only uplink. LAN and Tailscale die together and the remaining steps never run. Save the family's Wi-Fi first (`add_destination_wifi.sh`), and let the PC forget the builder's by itself after the move (`install_forget_wifi.sh`). |
| Looking for saved Wi-Fi in `/etc/NetworkManager/system-connections` on Mint 22 | It is empty. NetworkManager uses the netplan backend: each profile, password included, is `/etc/netplan/90-NM-<uuid>.yaml`. |
| Saved Wi-Fi inside Timeshift snapshots | Every snapshot carries the Wi-Fi passwords, and a restore puts `/etc` back as it was, without the family's Wi-Fi. `timeshift_exclude_wifi.py` leaves the profiles out of snapshots and restores. |
| A forget-the-Wi-Fi check soon after boot, or on one scan | After a power cut the router is still starting while the neighbours' networks are already visible, and a single scan often misses a network. The job waits 10 minutes, needs three misses 2 minutes apart, and never decides on an empty scan. |
| "The setup access is gone" while the work backup still has the child's `.ssh` | `kids-work-backup` copies the whole home folder. `.ssh/` is in `backup-exclude.txt`; delete it from older backup days at lock-down. |
| `ssh host sudo bash script.sh "Two Words"` | ssh joins the words and the remote shell splits them again, so the script gets `Two` and `Words`. Quote the whole remote command: `ssh host 'sudo bash script.sh "Two Words"'`. |
| A health check that treats any `nmcli` failure as "not found" | NetworkManager not answering (exit 8) is not "no such connection" (exit 10). The forget-Wi-Fi job only cleans up after exit 10. |
| `pkcheck --process` on another user's process without sudo | It exits 127, which reads as "not authorised". Run it with sudo. |
| Timeshift crashes after rsync (`free(): invalid pointer`) | Delete the partial snapshot directory and run it again. |
| Letting Linux choose the picture size on a TV | A 4K TV offered 4096x2160 and the desktop spilled past the panel's edges; a 2014 Intel HDMI port does 4K only at 30 Hz; and at any size but the designed one Nemo re-flows the desktop tiles. Lock one size with `install_display_lock.sh` (1080p at 60 Hz). |
| The PC starts before the TV is detected | X starts with no output and Cinnamon starts broken ("primaryMonitor is undefined"); it stays blank when the TV appears. The display lock forces the HDMI port on, so there is always a screen. |
| A display profile (`drm.edid_firmware`) without forcing the port | On kernel 7.0 an undetected port stays `disconnected`. It needs `video=<connector>:<size>@60D` as well; `install_display_lock.sh` sets both. |
| "Boot takes 17 s" from `systemd-analyze` | That ends before the desktop is drawn. The family saw 80 s of black. Measure "About to start Cinnamon" to "Cinnamon started at" in `~/.xsession-errors`. |
| Telling the family "40 seconds" from `/proc/uptime` or the journal | Those clocks start with Linux. Firmware and boot menu took another 10 to 15 s, so the real time was about a minute. Give times from the power switch, measured with a stopwatch, and round up. |
| A family that sees a blank TV switches the PC off and on | Each interrupted start makes the next one wait 30 s at GRUB's hidden menu (`recordfail`), so it looks even more dead. `install_display_lock.sh` sets `GRUB_RECORDFAIL_TIMEOUT=0`. Tell the family to wait a full minute. |
| An animated window during the desktop's own start, drawn with GTK | It moved for 8 s and then stood still for 28 s. GTK waits for the compositor to confirm each frame, and Cinnamon's compositor confirms nothing while the shell is starting. `window.set_frame_sync_enabled(False)` (GdkX11) fixes that half. |
| The same window, still frozen | The compositor also does not repaint while the shell starts, so an ordinary window's new frames never reach the screen. Once `_NET_WM_CM_S0` has an owner, reparent the window into the Composite overlay window: X draws its children straight to the screen. `_NET_WM_BYPASS_COMPOSITOR` did nothing. |
| "It looked fine" for an animation at start-up | A screenshot cannot show a freeze. Sample the screen several times a second during a real restart and count the samples that differ (`watch_start.py`). |
| A lightdm `display-setup-script` that shows a start-up picture | lightdm runs it for every X start, also for the login screen after a logout, where no desktop ever becomes ready: the picture covered the login screen until its time limit. Show it once per start (a marker file in `/run`). |
| A user service enabled with `systemctl --global enable` | It also runs for the support login, at every remote connection. Give it `ConditionUser=<child>`. |
| Trying to raise an Intel Mac's own start-up chime from Linux | `SystemAudioVolume` in NVRAM has an Apple attribute bit that efivarfs will not write. Play your own chime from the session instead (`start_chime.sh`). |
| A new HDMI sound sink | It starts at 40 % volume, and a change made seconds before a restart is not saved. Set 100 %, wait, then restart and read it back. |
| The safety check right after a start says "ssh not running" and "SSH accepts passwords" | SSH is started on demand by `ssh.socket`, and `sshd -T` fails until `/run/sshd` exists. `kids_pc_check.py` now counts the socket and makes the folder. |
| `sudo -u <child> env ... prog &` in a command sent over SSH | The sudo wrapper stays as the parent and keeps the SSH command from ending. Start session programs from a script file run as the child. |
| `systemctl show -p Result` of a unit that does not exist | Says `success`. A health check must first confirm the unit file exists (`kids_pc_check.py` matches by name pattern). |
