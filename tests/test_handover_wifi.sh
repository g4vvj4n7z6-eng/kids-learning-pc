#!/bin/bash
# Tests for forget_setup_wifi.sh and add_destination_wifi.sh with a stand-in nmcli (no real network is touched).
# Run:  bash tests/test_handover_wifi.sh
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
SCRIPTS="$HERE/../scripts"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
failures=0

# A stand-in nmcli driven by environment variables; it records every call in $STUB_LOG.
cat > "$WORK/nmcli" <<'EOF'
#!/bin/bash
echo "$*" >> "$STUB_LOG"
case "$*" in
    *"connection.uuid connection show"*)
        case "${STUB_PROFILE:-yes}" in yes) echo stub-uuid ;; down) exit 8 ;; *) exit 10 ;; esac ;;
    *"802-11-wireless.ssid connection show"*) echo "${STUB_SSID:-Setup Home}" ;;
    *"device wifi list"*) printf '%s' "${STUB_SCAN:-}" ;;
    *"NAME connection show"*) printf '%s' "${STUB_SAVED:-}" ;;
    *"connection add"*) exit "${STUB_ADD_EXIT:-0}" ;;
    *"connection delete"*) exit 0 ;;
esac
EOF
chmod +x "$WORK/nmcli"
export PATH="$WORK:$PATH" STUB_LOG="$WORK/calls.log"

expect() {  # expect "<test name>" "<text that must be in the output>" "<output>"
    if grep -qF -- "$2" <<<"$3"; then echo "ok    $1"; else echo "FAIL  $1: wanted \"$2\", got: $3"; failures=$((failures + 1)); fi
}
refuse() {  # refuse "<test name>" "<text that must NOT be in the output>" "<output>"
    if grep -qF -- "$2" <<<"$3"; then echo "FAIL  $1: found \"$2\" in: $3"; failures=$((failures + 1)); else echo "ok    $1"; fi
}
forget() { FORGET_DRY_RUN=1 FORGET_WAIT=0 bash "$SCRIPTS/forget_setup_wifi.sh" 2>&1; }

# --- forget_setup_wifi.sh ---
out=$(STUB_SCAN=$'Neighbour\nSetup Home\n' forget)
expect "keeps the setup Wi-Fi while it is in range" "in range; keeping it" "$out"
refuse "does not remove its job while in range" "would remove this job" "$out"

out=$(STUB_SCAN=$'Neighbour\nNew Family\n' forget)
expect "would delete when only other networks are seen" "would delete its profile" "$out"
expect "would remove its job after deleting" "would remove this job" "$out"

out=$(STUB_SCAN="" forget)
expect "does nothing when the scans see no network at all" "doing nothing" "$out"
refuse "an empty scan never deletes" "would delete" "$out"

out=$(STUB_SCAN=$'Setup Home-5G\nMy Setup Home\n' forget)
expect "a longer name that contains the setup name is a different network" "would delete its profile" "$out"

out=$(STUB_PROFILE=no forget)
expect "cleans up when the profile is already gone" "already gone" "$out"

out=$(STUB_PROFILE=down forget)
expect "does nothing when NetworkManager does not answer" "doing nothing" "$out"
refuse "keeps its job when NetworkManager does not answer" "would remove this job" "$out"

: > "$STUB_LOG"
STUB_SCAN=$'Neighbour\n' forget >/dev/null
refuse "a dry run never calls nmcli delete" "connection delete" "$(cat "$STUB_LOG")"

# --- add_destination_wifi.sh ---
add() { bash "$SCRIPTS/add_destination_wifi.sh" "$@" 2>&1; }
SECRET="correct-horse-42"
twice() { printf '%s\n%s\n' "$1" "$1"; }  # the password is asked for twice

: > "$STUB_LOG"
out=$(twice "$SECRET" |add "New Family")
expect "saves the destination Wi-Fi" "saved" "$out"
refuse "never prints the password" "$SECRET" "$out"
expect "asks NetworkManager to connect by itself" "connection.autoconnect yes" "$(cat "$STUB_LOG")"
expect "stores the name it was given" "ssid New Family" "$(cat "$STUB_LOG")"

: > "$STUB_LOG"
out=$(twice short | add "New Family")
expect "refuses a password under 8 characters" "8 to 63" "$out"
refuse "saves nothing after a bad password" "connection add" "$(cat "$STUB_LOG")"

: > "$STUB_LOG"
out=$(twice "$SECRET" |STUB_SAVED=$'Setup Home\nNew Family\n' add "New Family")
expect "refuses a name that is already saved" "already saved" "$out"
refuse "does not add a second profile" "connection add" "$(cat "$STUB_LOG")"

: > "$STUB_LOG"
twice "$SECRET" |add "Hidden Net" --hidden >/dev/null
expect "marks a hidden network" "wifi.hidden yes" "$(cat "$STUB_LOG")"

out=$(twice "$SECRET" |STUB_ADD_EXIT=4 add "New Family")
refuse "does not claim success when NetworkManager refuses" "saved \"New Family\"" "$out"

: > "$STUB_LOG"
out=$(printf '%s\n%s\n' "$SECRET" "correct-horse-43" | add "New Family")
expect "refuses two entries that differ" "did not match" "$out"
refuse "saves nothing after a mismatch" "connection add" "$(cat "$STUB_LOG")"

: > "$STUB_LOG"
out=$(twice "$SECRET" | add New Family)
expect "refuses a name that arrived split into two words" "usage" "$out"
refuse "saves nothing from a split name" "connection add" "$(cat "$STUB_LOG")"

echo
if [ "$failures" -eq 0 ]; then echo "all handover Wi-Fi tests passed"; else echo "$failures test(s) FAILED"; exit 1; fi
