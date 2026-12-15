# kids-learning-pc

A [Claude skill](https://docs.claude.com/en/docs/agents-and-tools/agent-skills) that turns an old PC, laptop or Intel Mac into a **Linux Mint learning computer for children**. It is offline-first, child-proof, and built for the actual kids who will use it: their names, ages and school board. Every piece was built and tested on a real machine (a Late-2014 Mac mini on a 1080p TV) for two children of different ages, then handed to a family that knows nothing about Linux.

## What the finished PC has

- **About 1,100 learning apps in 30 subject folders.** Maths, reading, typing, science, space, geography, coding, music, art, board games, puzzles and arcade games. All 198 GCompris activities open directly from the menu, and 128 PhET simulations run offline. Each entry says which child it suits.
- **An offline library.** 65 Kiwix collections: Wikipedia and Vikidia, picture-book libraries, Project Gutenberg, TED-Ed and TED talks, Crash Course, NASA's picture of the day, an offline world map, sheet music and more.
- **School lessons for the child's own board.** Only Creative-Commons content, with clickable lesson pages per class and subject (the DIKSHA downloader is included for India).
- **A desktop a child understands.** Subject boxes with plainly named icons, a light, large main menu, and a weekly screen-time counter.
- **Nothing hangs, nothing opens twice.** Every launcher runs through `lg-run`:
  - only one game at a time, and a double-click starts nothing extra;
  - full-screen games get their red dot back;
  - games that ignore the red dot are closed anyway;
  - hidden or stuck games are ended;
  - a big red **STOP** sign in the dock ends a frozen game;
  - a memory guard always picks the game, never the desktop.
- **Safe internet.** Family DNS filtering over DNS-over-TLS, a locked Firefox policy, game lobbies and chat blocked, and unfiltered streaming apps removed.
- **Hot-climate cooling.** A measured power cap, an earlier fan curve and a thermal safety net take full load from 84 °C to 72 °C. It also switches itself back on after a power cut.
- **Looked after without anyone noticing.** The children's own work (drawings, projects, game saves) is backed up every day, with 14 days kept, because Timeshift skips `/home`. A daily safety self-check confirms every protection is still in place and writes a report the parent can read remotely. uBlock Origin keeps ads off the online learning sites.
- **Gentle, never strict.** Spoken break reminders after 45 minutes and a bedtime warning, with nothing locked or closed. Each game says "Opening <name>" so a pre-reader knows she picked the right one. `kids-say` puts a big spoken message on the TV from anywhere.
- **The same picture on any TV.** A fixed display profile offers the TV one size only (1080p at 60 Hz), and the HDMI port is forced on, so a slow, sleeping or badly cabled TV still gets picture and sound, a 4K TV never gets an oversized desktop, and the tiles stay in their boxes.
- **A start children like to watch.** From about half a minute after power-on a penguin and a chick walk towards a flag among rockets, balloons and twinkling stars until the desktop is ready, and a chime plays from the PC and the TV, so nobody takes a black screen for a dead computer.
- **HDMI sound that just works on a TV,** and **remote support from anywhere** through Tailscale with a hidden key-only support login.
- **A clean handover.** The family's Wi-Fi is saved before the PC leaves, with the parent typing the password, so it goes online by itself at the new home. A Wi-Fi-only PC forgets the builder's Wi-Fi on its own once it has moved. Setup access is removed, and the one restore point that travels with the PC holds no setup access and no Wi-Fi password.

## The hard-won lessons baked in

- **Prove every app before a child touches it.** `hang_test.py` opens and closes all ~900 programs on hidden screens, each with its own D-Bus. With the child's real session bus, test apps popped an on-screen keyboard and an "Open With" box onto the child's screen. It also sweeps for leftovers: a setgid game hides its environment, so two hidden copies of Gravity Wars ran at full CPU for hours.
- **Double-clicks were the real "hang".** Two GCompris copies freeze together on the splash screen. And 18 of 1,100 games simply ignore the window's close button.
- **Testing HDMI sound by forcing the profile breaks it.** WirePlumber remembers "off" and never switches to the TV.
- **A Mac mini's firmware lets the CPU draw 100 W.** It runs at full turbo until it hits 100 °C.
- **Ask for the school board first.** 170 GB of the wrong board's videos is 170 GB a child never opens.
- **`tailscale up` with default settings silently replaces the family DNS filter.**
- **The first family saw a blank TV.** Their TV was detected late or not at all, the desktop had started with no screen and never recovered, and every start had 80 seconds of black while the library re-read its books. The logs showed all three.
- **Deleting the builder's Wi-Fi at handover cuts off a Wi-Fi-only PC for good,** and every old restore point still holds its password.

All of them are in [`references/traps.md`](references/traps.md).

## Install

**Claude Code:**

```bash
git clone https://github.com/g4vvj4n7z6-eng/kids-learning-pc ~/.claude/skills/kids-learning-pc
```

**Claude desktop app / claude.ai:** download `kids-learning-pc.skill` from the [latest release](https://github.com/g4vvj4n7z6-eng/kids-learning-pc/releases), drag it into a Claude chat, click **Save skill**.

You need a computer with Linux Mint 22 Cinnamon installed and SSH access to it from the machine Claude runs on.

## Use

> KIDSPC: turn this old Mac mini into a learning computer for my two kids, a 7-year-old and an 11-year-old, Karnataka state board, English medium. It will sit by a TV in a hot room.

## Layout

| Path | What |
|---|---|
| `SKILL.md` | When to use, phases, hard rules |
| `references/` | Build phases, traps, content choices, hardware and handover |
| `scripts/` | Menu builder and data, `lg-run` (`one_game.py`), hang test, desktop, library, filters, screen time, support login, handover Wi-Fi, printed guide |
| `config/` | Fan curve, power cap, thermal limit, power-on after cut, HDMI priority, memory guard, SSH, kiwix service and catalogue refresh |
| `tests/` | Tests for `lg-run`, screen time, the handover Wi-Fi scripts, the display profile, the library refresh, the safety check and the start-up animation |

## License

MIT
