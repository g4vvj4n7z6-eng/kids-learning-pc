---
name: kids-learning-pc
description: Use when turning a PC, old laptop or Intel Mac (Mac mini, MacBook) into a Linux Mint learning computer for children - hundreds of offline learning games sorted by subject, school lessons and an offline library, a child-proof desktop, safe internet, nothing that hangs or opens twice, HDMI TV sound, hot-climate cooling and remote support - or when such a kids' PC misbehaves (game stuck on splash screen, game will not close, hidden games eating CPU, no HDMI sound, blank TV or no picture after delivery, desktop spilling past the TV's edges, icons shuffled after a resolution change, long black screen at start). Trigger word KIDSPC.
---

# Kids' learning PC (Linux Mint)

## Overview

A full build of an offline-first learning computer for one or more named children of known ages. It is
tested end to end on a Late-2014 Mac mini (i5, 8 GB) driving a 1080p TV, then handed to a family that knows
nothing about Linux and maintained remotely.

**Core principle:** design every screen for the actual children, and prove every app opens and closes before
a child ever touches it. A child cannot recover from a hung game, a hidden window or a muted speaker, and the
family cannot either.

## When to use

- A parent wants an old computer turned into a learning PC for specific children (names, ages, school board).
- Symptoms on such a PC: a game "hangs" on its splash screen, the red dot does nothing, the PC runs hot or
  slow with nothing open, there is no sound on the TV, or the menu is dark or unreadable.
- **Not for:** school labs with many accounts (use Debian Edu or Lernstick), or under-5s who should not have a
  desktop at all.

## Ask first (decide from the parent's answers, not assumptions)

1. Each child's first name, age, class and **school board**. Curriculum content must match the board; check
   it before any download.
2. Hardware, disks and where it will live (room temperature, TV or monitor, Wi-Fi or offline).
3. Who maintains it later: remote support needs internet at the destination.

## Build phases

Follow **references/build-phases.md** step by step. Each phase ends with a check and a Timeshift snapshot.

| # | Phase | Main tools in `scripts/` |
|---|---|---|
| 1 | Install Mint, disks, Wi-Fi, input devices, setup access, Timeshift | config `media.conf` |
| 2 | Learning menu: about 1,100 entries in 30 subject folders | `menu_data/build_menu_data.py`, `install_flatpaks.sh`, `learning_menus.py`, `kids.json`, `check_menus.py`, optional `content/*` packs |
| 3 | Offline library and lessons | `library_setup.sh`, `library_open.py`, `verify_zims.py`, `lesson_page.py`, `diksha_dl.py` |
| 4 | Safety: family DNS, game-chat block, apps removed | `family_filter.sh`, `block_game_chat.sh` |
| 5 | Child-proofing: one game at a time, red dot, STOP, memory guard; extras: work backup, safety self-check, ad blocker, break/bedtime reminders, spoken messages | `one_game.py` → `/usr/local/bin/lg-run`, `stop_button.py`, `guard_system_apps.py`, `quit_when_closed.sh`, `install_extras.sh`, config `earlyoom` |
| 6 | Hang test of every entry (hidden screens) | `hang_test.py`, `run_offscreen.sh` |
| 7 | Desktop and menu look | `simple_desktop.py`, `light_menu.sh`, `wide_menu_patch.sh`, `screentime/` |
| 8 | Hardware: heat, one picture size on any TV, a start-up animation and chime, HDMI sound, power cuts | `config/*`, `heat_test.sh`, `install_display_lock.sh`, `make_edid.py`, `install_start_show.sh` |
| 9 | Remote support and handover | Tailscale, `support_setup.sh`, config `50-kids-pc.conf`, `add_destination_wifi.sh`, `install_forget_wifi.sh`, `timeshift_exclude_wifi.py`, `guide/build_guide.py` |

## Hard rules

- **Never test on the child's real screen (`:0`).** Use hidden Xvfb screens with their **own D-Bus**. Never
  kill apps in the child's session.
- **After every test, sweep for leftovers by nice level and by DISPLAY.** setgid games hide their environment.
- **Every launcher goes through `lg-run`.** Menu, desktop tiles and Mint's own apps; no exceptions.
- **Judge every item by whether a real child of that age would use it.** No chat, purchases, gambling, war
  themes or unfiltered streaming (remove Hypnotix). A six-year-old gets pictures, not paragraphs.
- **Lock the picture before handover.** `install_display_lock.sh` gives one size (1080p at 60 Hz) on any TV
  and forces the HDMI port on. Choose the size from the PC's limits, not the TV's label, and measure the
  time from the power switch to a visible desktop with a stopwatch: `systemd-analyze`, the journal and
  `/proc/uptime` all start counting 10 to 15 s later. Fill that time with
  `install_start_show.sh` (animation and chime): a black TV gets switched off.
- **Passwords:** the parent types them, in their own terminal (`sudo passwd <user>`). Never set or see one.
- **Before going public or handing over:** remove the setup key and the setup sudo rule (`90-setup`; the
  hidden `support` login keeps its own rule), the builder's Wi-Fi, and every old Timeshift snapshot (they
  hold all three). Follow the lock-down order in hardware-and-handover.md.
- **Never delete the only Wi-Fi a PC has.** On a PC without Ethernet the builder's Wi-Fi is the only way in:
  save the family's Wi-Fi first (`add_destination_wifi.sh`, the parent types the password), and let the PC
  forget the builder's Wi-Fi by itself once it has moved (`install_forget_wifi.sh`).

## Common mistakes

Read **references/traps.md** before starting; every entry cost real time. The worst ones:

| Mistake | Result |
|---|---|
| Testing launchers on `:0` "as the child" | Windows, sounds and dialogs land on the child's screen mid-use |
| Making games full-screen "for the TV" | No red dot: a child cannot close the game |
| `tailscale up` without `--accept-dns=false` | MagicDNS replaces the family DNS filter |
| Curriculum from a different board (e.g. NCERT/CBSE for a state-board child) | Gigabytes the child never opens |
| Double-click starts two copies | GCompris and others freeze together on the splash screen |
| Testing on the real session bus | On-screen keyboard and "Open With" boxes pop up on the child's screen |
| Trusting an off-screen screenshot | It runs a fresh Cinnamon; the live desktop may still show the old menu |
| `pkill -f` inside `ssh '...'` | Kills your own SSH shell |
| HDMI sound "tested" by forcing the profile | WirePlumber saves HDMI=off and never switches on for the TV |
| Default firmware power limit on a Mac mini | Full turbo up to 100 °C; throttles in a hot room |
| Letting Linux pick the TV's picture size | 4096x2160 spills past a 4K panel, 4K runs at 30 Hz, and the desktop tiles get re-flowed |
| Starting before the TV is detected, without the display lock | Cinnamon starts with no screen and stays blank when the TV appears |
| Judging a start-up animation from one screenshot | It froze for 28 s while the desktop loaded; only sampling the screen during a real restart showed it |
| Deleting the builder's Wi-Fi from a Wi-Fi-only PC during the lock-down | Offline for good: LAN and Tailscale die together and the rest of the lock-down never runs |
| Leaving saved Wi-Fi inside Timeshift snapshots | The builder's Wi-Fi password travels with the PC, and a later restore wipes the family's Wi-Fi |

See **references/content.md** for the curated content list and filters, and
**references/hardware-and-handover.md** for cooling, the display lock, a blank-TV diagnosis, the start-up
animation and chime, sound, power, Tailscale and the lock-down.
