#!/bin/bash
# Test launchers on an invisible screen: own X server (Xvfb), own window manager, own session bus.
# Nothing appears on the computer's real screen and no app reuses a copy the children have open.
# Usage on the computer: ./run_offscreen.sh OUT_DIR [GLOB]
set -eu
cd "$(dirname "$0")"
exec xvfb-run -a -s "-screen 0 1440x900x24" dbus-run-session -- bash -c '
  metacity --replace >/dev/null 2>&1 &
  sleep 2
  OFFSCREEN=1 python3 test_launchers.py "$@"
' _ "$@"
