#!/usr/bin/python3
"""One game at a time on the children's mini (parent's request).

Rules: nothing starts twice, and while a game is open no other game starts.
Lessons, the offline library, the browser and small helpers (calculator, dictionary) are not games:
they only refuse a second copy of the same item, so a lesson can stay open next to a game.

Installed as /usr/local/bin/lg-run. Two uses:
  lg-run LAUNCHER.desktop        start the program in the launcher's X-LG-Exec line (what the menu calls)
  lg-run --guard FILE.desktop..  rewrite launchers so their Exec goes through lg-run (safe to repeat)
The menu builder (learning_menus.py) and the desktop builder (simple_desktop.py) call guarded_text() themselves.
"""
from __future__ import annotations

import configparser
import fcntl
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

LG_RUN = "/usr/local/bin/lg-run"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
STATE = RUNTIME / "lg-run.json"
LOCK = RUNTIME / "lg-run.lock"
REPEAT_SECONDS = 10  # a second click on the same item this soon is a double-click, not a new start
NOT_GAMES = {"firefox", "library-open", "xdg-open", "qalculate-gtk", "gnome-calculator", "gnome-dictionary",
             "evince", "xreader", "xed", "nemo"}
SHELLS = {"sh", "bash", "env", "nice", "flatpak", "python3"}
GAME_OOM_SCORE = 500  # games are the first thing the memory guard (earlyoom) ends; the desktop is last
WATCH_SECONDS = 1.5  # how often a running game is checked
LINGER_SECONDS = 12  # a game with no window left this long is stopped (splash-to-main handovers take ~2 s)
NO_WINDOW_SECONDS = 150  # a game that never shows a window is stopped after this (0 A.D. takes ~40 s here)
FIELD_CODES_DROPPED = {"%i", "%k", "%d", "%D", "%n", "%N", "%v", "%m"}
FILE_CODES = ("%f", "%F", "%u", "%U")  # passed through, so a PDF double-clicked in Files still opens


# ---------- rewriting launchers ----------

def guarded_text(text: str, path: str) -> str:
    """The launcher text with its main Exec sent through lg-run. Already-guarded text comes back unchanged."""
    lines = text.splitlines()
    if any(line.startswith("X-LG-Exec=") for line in lines):
        return text
    out, section = [], ""
    for line in lines:
        if line.startswith("["):
            section = line.strip()
        if section == "[Desktop Entry]" and line.startswith("Exec="):
            original = line[len("Exec="):]
            codes = [code for code in FILE_CODES if code in original.split()][:1]
            out.append(" ".join([f'Exec={LG_RUN} "{path}"', *codes]))
            out.append("X-LG-Exec=" + original)
            continue
        if section == "[Desktop Entry]" and line.startswith("DBusActivatable="):
            continue  # D-Bus activation would skip Exec, and with it the guard
        out.append(line)
    return "\n".join(out) + "\n"


def guard_files(paths: list[str]) -> None:
    for name in paths:
        path = Path(name)
        text = path.read_text(encoding="utf-8", errors="replace")
        new = guarded_text(text, str(path))
        if new != text:
            with open(path, "w", encoding="utf-8") as handle:  # in place, so Nemo's "trusted" mark stays
                handle.write(new)


# ---------- reading a launcher ----------

def read_launcher(path: Path, files: tuple[str, ...] = ()) -> tuple[str, list[str]]:
    """The launcher's name and real command; files (from a double-click in Files) fill %f/%u/%F/%U."""
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str
    with open(path, encoding="utf-8", errors="replace") as handle:
        parser.read_file(handle)
    entry = parser["Desktop Entry"]
    name = entry.get("Name", path.stem)
    words = []
    for word in shlex.split(entry["X-LG-Exec"]):
        if word == "%c":
            words.append(name)
        elif word == "%%":
            words.append("%")
        elif word in ("%f", "%u"):
            words.extend(files[:1])
        elif word in ("%F", "%U"):
            words.extend(files)
        elif word not in FIELD_CODES_DROPPED:
            words.append(word)
    return name, words


def launcher_flag(path: Path, key: str) -> bool:
    """True when the launcher has KEY=true (X-LG-ForceClose, X-LG-NotGame)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    return f"\n{key}=true" in "\n" + text


def is_game(command: list[str]) -> bool:
    return not any(Path(word).name in NOT_GAMES for word in command[:2])


# ---------- processes and windows ----------

def process_table() -> dict[int, tuple[int, int]]:
    """pid -> (parent pid, session id), read from /proc."""
    table = {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            stat = (entry / "stat").read_text()
        except OSError:
            continue
        fields = stat[stat.rindex(")") + 2:].split()
        table[int(entry.name)] = (int(fields[1]), int(fields[3]))
    return table


def session_alive(sid: int, table: dict[int, tuple[int, int]]) -> bool:
    return any(session == sid for _, session in table.values())


def in_session(pid: int, sid: int, table: dict[int, tuple[int, int]]) -> bool:
    for _ in range(64):
        if pid not in table:
            return False
        parent, session = table[pid]
        if session == sid:
            return True
        pid = parent
    return False


def window_owners() -> dict[str, int] | None:
    """window id (as wmctrl prints it) -> the real pid of the program that drew it, from the X server itself.

    Flatpak games put a sandbox pid in their window properties; the X-Resource extension gives the true one.
    """
    try:
        from Xlib import X, display
        from Xlib.ext import res
        screen = display.Display()
        try:
            root = screen.screen().root
            clients = root.get_full_property(screen.intern_atom("_NET_CLIENT_LIST"), X.AnyPropertyType)
            owners = {}
            for wid in clients.value if clients else []:
                reply = screen.res_query_client_ids([{"client": wid, "mask": res.LocalClientPIDMask}])
                pids = [value for client in reply.ids if client.spec.mask & res.LocalClientPIDMask
                        for value in client.value]
                if pids:
                    owners[f"0x{wid:08x}"] = pids[0]
            return owners
        finally:
            screen.close()
    except Exception:  # no Xlib or no X-Resource: fall back to matching window classes
        return None


def game_windows(item: dict, table: dict[int, tuple[int, int]]) -> list[str]:
    """The item's window ids."""
    owners = window_owners()
    if owners is not None:
        return [wid for wid, pid in owners.items() if in_session(pid, item["sid"], table)]
    listing = subprocess.run(["wmctrl", "-lpx"], capture_output=True, text=True, errors="replace").stdout.splitlines()
    hints = {word.lower().split(".")[-1] for word in item["command"] if "." in word and not word.startswith("-")}
    hints |= {Path(item["command"][0]).name.lower()}
    hints = {hint for hint in hints if len(hint) >= 3 and hint not in SHELLS}
    found = []
    for line in listing:
        parts = line.split(None, 4)
        if len(parts) < 4:
            continue
        wid, pid, wm_class = parts[0], int(parts[2]), parts[3].lower()
        if in_session(pid, item["sid"], table) or any(hint in wm_class for hint in hints):
            found.append(wid)
    return found


def raise_windows(item: dict, table: dict[int, tuple[int, int]]) -> None:
    for wid in game_windows(item, table):
        subprocess.run(["wmctrl", "-i", "-a", wid], capture_output=True)


def make_red_dot_close(wid: str) -> None:
    """For games that ignore the red dot: drop WM_DELETE_WINDOW from the window's protocols.

    Without it, Cinnamon's window manager closes the window by cutting the game's connection to the screen,
    which ends the game. Only for launchers marked X-LG-ForceClose=true (games that never save on quit).
    """
    try:
        from Xlib import display
        screen = display.Display()
        try:
            window = screen.create_resource_object("window", int(wid, 16))
            delete = screen.intern_atom("WM_DELETE_WINDOW")
            protocols = window.get_wm_protocols()
            if delete in protocols:
                window.set_wm_protocols([atom for atom in protocols if atom != delete])
                screen.sync()
        finally:
            screen.close()
    except Exception:
        pass  # the window may already be gone


def unfullscreen(wid: str) -> None:
    state = subprocess.run(["xprop", "-id", wid, "_NET_WM_STATE"], capture_output=True, text=True, errors="replace").stdout
    if "_NET_WM_STATE_FULLSCREEN" in state:
        subprocess.run(["wmctrl", "-i", "-r", wid, "-b", "remove,fullscreen"], capture_output=True)
        subprocess.run(["wmctrl", "-i", "-r", wid, "-b", "add,maximized_vert,maximized_horz"], capture_output=True)


def end_session(sid: int) -> None:
    """Stop everything the game started, sandboxed parts included."""
    for signal_number, wait in ((15, 3.0), (9, 2.0)):  # ask nicely, then force (a frozen game ignores 15)
        table = process_table()
        pids = [pid for pid in table if in_session(pid, sid, table)]
        if not pids:
            return
        for pid in pids:
            try:
                os.kill(pid, signal_number)
            except OSError:
                pass
        deadline = time.time() + wait
        while time.time() < deadline and session_alive(sid, process_table()):
            time.sleep(0.2)


def watch_game(item: dict) -> None:
    """Runs beside every game until it ends. Parent's request: "it can never hang".

    - a full-screen window is put back in a normal window, so the red dot shows (F11 later on too)
    - once the game's windows have closed, whatever it leaves running is stopped after LINGER_SECONDS,
      so an invisible game never blocks the next one
    - a game that never shows a window within NO_WINDOW_SECONDS is stopped for the same reason
    """
    start = last_seen = time.time()
    seen = False
    while session_alive(item["sid"], table := process_table()):
        windows = game_windows(item, table)
        reliable = window_owners() is not None  # never stop a game on a guess from window classes
        now = time.time()
        if windows:
            seen, last_seen = True, now
            for wid in windows:
                if item["game"]:  # an app like Zoom keeps its own full-screen (a meeting)
                    unfullscreen(wid)
                if item.get("force_close"):
                    make_red_dot_close(wid)
        elif reliable and ((seen and now - last_seen > LINGER_SECONDS)
                           or (not seen and now - start > NO_WINDOW_SECONDS)):
            end_session(item["sid"])
            return
        time.sleep(WATCH_SECONDS)


def speak(text: str) -> None:
    """Say it aloud through kids-speak, without waiting (silent if it isn't installed or LG_QUIET=1)."""
    if shutil.which("kids-speak"):
        subprocess.Popen(["kids-speak", text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)


def tell(text: str) -> None:
    subprocess.Popen(["zenity", "--info", "--no-wrap", "--title=One game at a time", "--timeout=10",
                      f"--text=<span size='x-large'>{text}</span>"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


# ---------- starting ----------

def load_state() -> list[dict]:
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return []


def start(path: Path, files: tuple[str, ...] = ()) -> None:
    name, command = read_launcher(path, files)
    game = is_game(command) and not launcher_flag(path, "X-LG-NotGame")
    with open(LOCK, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        table = process_table()
        now = time.time()
        items = [i for i in load_state() if session_alive(i["sid"], table) or now - i["started"] < REPEAT_SECONDS]
        # opening a file (a PDF from Files) is never "the same item twice": each document gets its window
        same = None if files else next((i for i in items if i["file"] == str(path)), None)
        busy = next((i for i in items if game and i["game"] and session_alive(i["sid"], table)), None)
        if same is None and busy is None:
            child = os.fork()
            if child == 0:
                os.setsid()
                try:
                    if game:  # if memory runs out, the memory guard ends the game, not the desktop
                        Path("/proc/self/oom_score_adj").write_text(str(GAME_OOM_SCORE))
                    os.execvp(command[0], command)
                finally:
                    os._exit(127)
            items.append({"sid": child, "file": str(path), "name": name, "game": game,
                          "command": command, "started": now,
                          "force_close": launcher_flag(path, "X-LG-ForceClose")})
        STATE.write_text(json.dumps(items))
    started = items[-1] if same is None and busy is None else None
    # X-LG-QuitWhenClosed: an app that hides in the tray (Zoom) is ended once its windows are closed.
    # Parent's request: "I don't want zoom to be running on the mac unless it is started".
    watched = game or launcher_flag(path, "X-LG-QuitWhenClosed")
    if started is not None and watched and os.fork() == 0:
        os.setsid()  # the watcher lives in its own session, so it never counts as part of the game
        watch_game(started)
        os._exit(0)
    if started is not None and not files:
        speak(f"Opening {name}")  # a young child hears that she picked the right one
    if same is not None:
        raise_windows(same, table)
    elif busy is not None:
        raise_windows(busy, table)
        tell(f"{escape(busy['name'])} is still open.\n\nClose it first, then start {escape(name)}.")


def stop_games() -> None:
    """The dock's Stop game button (parent's request): end every running game, stuck or not."""
    with open(LOCK, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        table = process_table()
        running = [i for i in load_state() if i["game"] and session_alive(i["sid"], table)]
    if not running:
        tell("No game is open.")
        return
    for item in running:
        end_session(item["sid"])


def escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def main() -> None:
    if len(sys.argv) >= 2 and sys.argv[1] == "--guard":
        guard_files(sys.argv[2:])
        return
    if sys.argv[1:] == ["--stop"]:
        stop_games()
        return
    if len(sys.argv) < 2:
        raise SystemExit("usage: lg-run LAUNCHER.desktop [FILE...] | lg-run --stop | lg-run --guard FILE.desktop...")
    start(Path(sys.argv[1]), tuple(sys.argv[2:]))


if __name__ == "__main__":
    main()
