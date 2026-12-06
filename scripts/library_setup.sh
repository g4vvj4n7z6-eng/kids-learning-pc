#!/usr/bin/env bash
# Offline Library on the computer: serves every finished .zim in /media/Media/Library/zim at http://127.0.0.1:8090
# (this computer only), rebuilt at every start. Run with sudo once; re-run "kiwix-library-refresh" after adding files.
set -euo pipefail

ZIM_DIR=/media/Media/Library/zim
LIBRARY=/media/Media/Library/library.xml
REFRESH=/usr/local/bin/kiwix-library-refresh
UNIT=/etc/systemd/system/kiwix-library.service
PORT=8090

cat > "$REFRESH" <<EOF
#!/usr/bin/env bash
# Rebuild the library from finished downloads only (a file with an .aria2 control file is still downloading).
set -u
tmp=\$(mktemp -p "$(dirname "$LIBRARY")" .library-XXXXXX.xml)  # same folder: kiwix-manage stores relative paths
rm -f "\$tmp"
for zim in $ZIM_DIR/*.zim; do
    [ -e "\$zim" ] || continue
    [ -e "\$zim.aria2" ] && continue
    kiwix-manage "\$tmp" add "\$zim" >/dev/null 2>&1 || echo "could not add \$zim" >&2
done
[ -e "\$tmp" ] && mv "\$tmp" "$LIBRARY" && chmod 644 "$LIBRARY"
EOF
chmod 755 "$REFRESH"

cat > "$UNIT" <<EOF
[Unit]
Description=Offline Library (Kiwix) for this computer only
RequiresMountsFor=/media/Media
After=local-fs.target

[Service]
User=user
ExecStartPre=$REFRESH
ExecStart=/usr/bin/kiwix-serve --library $LIBRARY --monitorLibrary --address=127.0.0.1 --port=$PORT
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now kiwix-library.service
sleep 3
systemctl is-active kiwix-library.service
