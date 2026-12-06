#!/bin/bash
# Make a tray-hiding app (Zoom, Discord-style apps) quit fully when its last window closes, and never start at login.
# It gets a guarded copy of its launcher in ~/.local/share/applications marked X-LG-NotGame + X-LG-QuitWhenClosed:
# lg-run then watches it and ends it 12 s after its windows are gone (a tray-hidden Zoom held ~1 GB of RAM).
# Usage: bash quit_when_closed.sh /usr/share/applications/Zoom.desktop [autostart-name ...]
set -euo pipefail
SRC="${1:?usage: quit_when_closed.sh /usr/share/applications/APP.desktop [autostart-names...]}"; shift
DST="$HOME/.local/share/applications/$(basename "$SRC")"
SCRIPTS="$(cd "$(dirname "$0")" && pwd)"

python3 - "$SRC" "$DST" "$SCRIPTS" <<'EOF'
import sys
from pathlib import Path
src, dst, scripts = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
sys.path.insert(0, scripts)
from one_game import guarded_text
text = guarded_text(src.read_text(encoding="utf-8", errors="replace"), str(dst))
text = text.replace("[Desktop Entry]\n", "[Desktop Entry]\nX-LG-NotGame=true\nX-LG-QuitWhenClosed=true\n", 1)
dst.parent.mkdir(parents=True, exist_ok=True)
dst.write_text(text, encoding="utf-8")
print("\n".join(line for line in text.splitlines() if line.startswith(("Exec", "X-LG"))))
EOF

# Block the app's own "start at login" option (it writes one of these names).
for name in "$@"; do
  printf "[Desktop Entry]\nType=Application\nName=%s (no start-up)\nHidden=true\n" "$name" > "$HOME/.config/autostart/$name.desktop"
done
# Point a Plank dock item at the guarded copy, if there is one.
for item in "$HOME"/.config/plank/dock1/launchers/*.dockitem; do
  [ -e "$item" ] || continue
  if grep -q "$(basename "$SRC")" "$item"; then
    printf "[PlankDockItemPreferences]\nLauncher=file://%s\n" "$DST" > "$item"
    echo "dock item now uses $DST"
  fi
done
