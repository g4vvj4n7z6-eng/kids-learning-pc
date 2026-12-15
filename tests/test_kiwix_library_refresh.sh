#!/bin/bash
# Tests for kiwix-library-refresh with a stand-in kiwix-manage. Run: bash test_kiwix_library_refresh.sh
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
failures=0
mkdir -p "$WORK/bin" "$WORK/lib/zim"
cat > "$WORK/bin/kiwix-manage" <<'STUB'
#!/bin/bash
echo "$3" >> "$CALLS"; echo "<book path=\"$3\"/>" >> "$1"
STUB
chmod +x "$WORK/bin/kiwix-manage"
export PATH="$WORK/bin:$PATH" CALLS="$WORK/calls" KIWIX_LIBRARY_DIR="$WORK/lib"
refresh() { : > "$CALLS"; bash "$HERE/../config/kiwix-library-refresh" 2>&1; }
check() { if [ "$2" = "$3" ]; then echo "ok    $1"; else echo "FAIL  $1: wanted $2, got $3"; failures=$((failures + 1)); fi; }

touch "$WORK/lib/zim/a.zim" "$WORK/lib/zim/b.zim" "$WORK/lib/zim/c.zim" "$WORK/lib/zim/c.zim.aria2"
refresh >/dev/null
check "first run adds every finished book" 2 "$(wc -l < "$CALLS")"
check "a book still downloading is left out" 0 "$(grep -c 'c.zim' "$WORK/lib/library.xml")"

sleep 1.1; touch "$WORK/lib/library.xml"
out=$(refresh)
check "nothing changed: no book is read again" 0 "$(wc -l < "$CALLS")"
check "nothing changed: says so" 1 "$(grep -c 'up to date' <<<"$out")"

sleep 1.1; rm "$WORK/lib/zim/c.zim.aria2"
refresh >/dev/null
check "a finished download triggers a rebuild" 3 "$(wc -l < "$CALLS")"

sleep 1.1; touch "$WORK/lib/library.xml"; sleep 1.1; rm "$WORK/lib/zim/a.zim"
refresh >/dev/null
check "a deleted book triggers a rebuild" 2 "$(wc -l < "$CALLS")"
check "the deleted book is gone from the catalogue" 0 "$(grep -c 'a.zim' "$WORK/lib/library.xml")"

touch "$WORK/lib/.library-old1.xml" "$WORK/lib/.library-old2.xml"
sleep 1.1; touch "$WORK/lib/library.xml"
refresh >/dev/null
check "half-built catalogues from interrupted runs are removed" 0 "$(ls -A "$WORK/lib" | grep -c '^\.library-')"

rm -f "$WORK/lib/zim/"*.zim "$WORK/lib/library.xml"
out=$(refresh)
check "no finished book: does not claim a rebuild" 0 "$(grep -c 'catalogue rebuilt' <<<"$out")"
check "no finished book: says none was found" 1 "$(grep -c 'no finished book' <<<"$out")"

echo; [ "$failures" -eq 0 ] && echo "all library refresh tests passed" || { echo "$failures FAILED"; exit 1; }
