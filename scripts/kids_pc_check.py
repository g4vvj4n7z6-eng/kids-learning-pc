#!/usr/bin/python3
"""Daily safety self-check for the kids' PC: is every protection still in place? Reports only, changes nothing.

Installed as /usr/local/sbin/kids-pc-check, run as root by kids-pc-check.timer (a few minutes after boot, then
daily). Writes /var/log/kids-pc-check.txt (one line per check, OK or PROBLEM) and .json, so the parent can read it
remotely: ssh support@<pc> cat /var/log/kids-pc-check.txt
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

CHILD = os.environ.get("KIDS_USER", "user")
HOME = Path("/home") / CHILD
DATA = Path("/media/Media")
OUT = Path("/var/log/kids-pc-check")
MAX_CPU_C = 90  # a reading above this right after boot means something is running hot
MIN_FREE_GB = {"/": 5, str(DATA): 20}
SERVICES = ["earlyoom", "mbpfan", "thermald", "kiwix-library", "tailscaled", "ssh"]
# boot-time fixes, found by name pattern so differently named copies are checked too
ONESHOT_PATTERNS = ["*power-cap.service", "*power-on-after-cut.service"]
# Started on demand by its socket (Ubuntu and Mint do this for SSH): up while the socket listens.
SOCKET_ACTIVATED = {"ssh": "ssh.socket"}
SSHD_RUNTIME_DIR = Path("/run/sshd")
# "activating" for these means a long start-up job is still running (the library reading its books).
SLOW_STARTERS = {"kiwix-library"}
DISPLAY_GRUB_FILE = Path("/etc/default/grub.d/60-kids-display.cfg")
DISPLAY_PROFILE = Path("/lib/firmware/edid/kids-display.bin")


def run(args: list[str]) -> str:
    try:
        return subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def check_dns() -> tuple[bool, str]:
    conf = "\n".join(p.read_text() for p in Path("/etc/systemd/resolved.conf.d").glob("*.conf"))
    if "cleanbrowsing" not in conf.lower():
        return False, "family DNS settings missing from /etc/systemd/resolved.conf.d"
    status = run(["resolvectl", "status"])
    if "185.228.168" not in status:
        return False, "family DNS servers not in use (resolvectl status)"
    return True, "family DNS filter in use (CleanBrowsing over DNS-over-TLS)"


def check_hosts() -> tuple[bool, str]:
    hosts = Path("/etc/hosts").read_text()
    blocked = len(re.findall(r"^0\.0\.0\.0\s", hosts, re.M))
    return blocked > 10, f"{blocked} game-chat and lobby hosts blocked in /etc/hosts"


def check_firefox() -> tuple[bool, str]:
    path = Path("/etc/firefox/policies/policies.json")
    if not path.exists():
        return False, "Firefox policy file missing"
    policy = json.loads(path.read_text()).get("policies", {})
    problems = []
    if policy.get("DNSOverHTTPS", {}).get("Enabled") is not False:
        problems.append("DNS-over-HTTPS not locked off")
    if not policy.get("BlockAboutConfig"):
        problems.append("about:config not blocked")
    if "uBlock0@raymondhill.net" not in policy.get("ExtensionSettings", {}):
        problems.append("ad blocker not in policy")
    return not problems, "; ".join(problems) or "Firefox locked down (DoH off, about:config blocked, ad blocker)"


def check_guard() -> tuple[bool, str]:
    if not Path("/usr/local/bin/lg-run").exists():
        return False, "lg-run (one game at a time) missing"
    menu = list((HOME / ".local/share/applications").glob("lg-*.desktop"))
    tiles = list((HOME / "Desktop").glob("*.desktop"))
    unguarded = [p.name for p in menu + tiles if "X-LG-Exec=" not in p.read_text(errors="replace")]
    if unguarded:
        return False, f"{len(unguarded)} launchers bypass lg-run, e.g. {unguarded[:3]}"
    return True, f"{len(menu)} menu entries and {len(tiles)} desktop tiles go through lg-run"


def is_up(service: str) -> bool:
    units = {service, SOCKET_ACTIVATED.get(service, service)}
    good = {"active", "activating"} if service in SLOW_STARTERS else {"active"}
    return any(run(["systemctl", "is-active", unit]).strip() in good for unit in units)


def check_services() -> tuple[bool, str]:
    down = [s for s in SERVICES if not is_up(s)]
    failed = []
    for pattern in ONESHOT_PATTERNS:
        units = [p.name for p in Path("/etc/systemd/system").glob(pattern)]
        if not units:
            failed.append(f"{pattern} not installed")  # a missing unit reports Result=success
        failed += [u for u in units if run(["systemctl", "show", "-p", "Result", "--value", u]).strip()
                   != "success" or run(["systemctl", "is-enabled", u]).strip() != "enabled"]
    problems = [f"{s} not running" for s in down] + [f"{s} failed or disabled" for s in failed]
    return not problems, "; ".join(problems) or "memory guard, fan, heat limit, library, remote access, power-on all up"


def check_power_cap() -> tuple[bool, str]:
    path = Path("/sys/class/powercap/intel-rapl:0/constraint_0_power_limit_uw")
    if not path.exists():
        return True, "no Intel power cap on this hardware"
    watts = int(path.read_text()) // 1_000_000
    return watts <= 25, f"CPU sustained power limit {watts} W"


def check_temperature() -> tuple[bool, str]:
    temps = [int(p.read_text()) // 1000 for p in Path("/sys/class/thermal").glob("thermal_zone*/temp")]
    hottest = max(temps, default=0)
    return hottest < MAX_CPU_C, f"CPU {hottest} °C"


def check_disks() -> tuple[bool, str]:
    notes, ok = [], True
    for mount, minimum in MIN_FREE_GB.items():
        if not os.path.ismount(mount):
            ok = False
            notes.append(f"{mount} not mounted")
            continue
        free = shutil.disk_usage(mount).free // 2**30
        ok &= free >= minimum
        notes.append(f"{mount} {free} GB free")
    smart = run(["smartctl", "-H", "/dev/sda"]) + run(["smartctl", "-H", "/dev/sdb"])
    if "FAILED" in smart:
        ok = False
        notes.append("a disk reports SMART FAILED")
    return ok, ", ".join(notes)


def check_backups() -> tuple[bool, str]:
    days = sorted((DATA / "Backups/kids-work").glob("20*"))
    if not days:
        return False, "no backup of the children's work yet"
    age = (time.time() - days[-1].stat().st_mtime) / 86400
    return age < 3, f"children's work last backed up {days[-1].name} ({len(days)} days kept)"


def check_removed_apps() -> tuple[bool, str]:
    back = [pkg for pkg in ("hypnotix", "mintchat") if "ii " in run(["dpkg", "-l", pkg])]
    return not back, f"came back: {back}" if back else "Hypnotix and Mint chat stay removed"


def check_ssh() -> tuple[bool, str]:
    # `sshd -T` refuses to run without this folder, and on-demand SSH only makes it at the first login.
    SSHD_RUNTIME_DIR.mkdir(mode=0o755, exist_ok=True)
    config = run(["sshd", "-T"])
    if not config:
        return False, "could not read the SSH settings"
    keys_only = "passwordauthentication no" in config
    return keys_only, "SSH keys only" if keys_only else "SSH accepts passwords"


def check_display(cmdline: str | None = None) -> tuple[bool, str]:
    """One picture size on any TV, HDMI port forced on (install_display_lock.sh)."""
    if not DISPLAY_GRUB_FILE.exists():
        return False, "no display lock: the picture size depends on the TV (install_display_lock.sh)"
    if cmdline is None:
        cmdline = Path("/proc/cmdline").read_text()
    forced = [word for word in cmdline.split() if word.startswith("video=") and word.endswith("D")]
    if "drm.edid_firmware=" not in cmdline or not forced:
        return False, "display lock installed but not active in this start: restart the PC"
    if not DISPLAY_PROFILE.exists():
        return False, f"display profile missing: {DISPLAY_PROFILE}"
    return True, f"picture locked ({forced[0].split(':')[-1].rstrip('D')}), HDMI port forced on"


CHECKS = [("Family DNS", check_dns), ("Game-chat block", check_hosts), ("Firefox", check_firefox),
          ("One game at a time", check_guard), ("Services", check_services), ("Power cap", check_power_cap),
          ("Temperature", check_temperature), ("Disks", check_disks), ("Work backup", check_backups),
          ("Removed apps", check_removed_apps), ("SSH", check_ssh), ("Display", check_display)]


def main() -> None:
    results = []
    for name, check in CHECKS:
        try:
            ok, detail = check()
        except Exception as error:  # a broken check is itself a finding
            ok, detail = False, f"check failed: {error}"
        results.append({"check": name, "ok": ok, "detail": detail})
    stamp = time.strftime("%Y-%m-%d %H:%M")
    problems = sum(not r["ok"] for r in results)
    lines = [f"Kids PC check {stamp}: {'ALL OK' if not problems else f'{problems} PROBLEM(S)'}"]
    lines += [f"{'OK     ' if r['ok'] else 'PROBLEM'}  {r['check']}: {r['detail']}" for r in results]
    OUT.with_suffix(".txt").write_text("\n".join(lines) + "\n")
    OUT.with_suffix(".json").write_text(json.dumps({"time": stamp, "results": results}, indent=1))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
