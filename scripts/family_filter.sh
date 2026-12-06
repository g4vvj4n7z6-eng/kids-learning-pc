#!/usr/bin/env bash
# Family-safe web filtering for the Mac mini (run with sudo).
#
# All DNS goes to CleanBrowsing's free Family Filter over DNS-over-TLS, so it
# works on any Wi-Fi and a router cannot intercept or override it:
#   - blocks adult, proxy/VPN and mixed-content sites (e.g. Reddit)
#   - forces SafeSearch on Google, Bing, DuckDuckGo and Restricted Mode on YouTube
# NetworkManager stops handing out the router's DNS, and Firefox is locked to the
# system resolver (no DNS-over-HTTPS bypass, no about:config).
#
# Undo: sudo bash family_filter.sh --undo
set -euo pipefail

RESOLVED_CONF=/etc/systemd/resolved.conf.d/90-family-filter.conf
NM_CONF=/etc/NetworkManager/conf.d/90-family-filter.conf
POLICIES=/etc/firefox/policies/policies.json
BACKUP_DIR=/home/user/setup/backup
FILTER_HOST=family-filter-dns.cleanbrowsing.org

apply_network() {
  mkdir -p "$(dirname "$RESOLVED_CONF")"
  cat > "$RESOLVED_CONF" <<EOF
[Resolve]
DNS=185.228.168.168#$FILTER_HOST 185.228.169.168#$FILTER_HOST 2a0d:2a00:1::#$FILTER_HOST 2a0d:2a00:2::#$FILTER_HOST
DNSOverTLS=yes
Domains=~.
FallbackDNS=
EOF
  # dns=none alone still lets NetworkManager push the router's DNS into resolved.
  printf '[main]\ndns=none\nsystemd-resolved=false\n' > "$NM_CONF"
  systemctl restart systemd-resolved
  # Restarting NetworkManager drops Wi-Fi for a few seconds; run it detached.
  systemd-run --collect bash -c "sleep 2; systemctl restart NetworkManager"
}

apply_firefox() {
  mkdir -p "$BACKUP_DIR"
  [ -f "$BACKUP_DIR/policies.json.before-filter" ] || cp "$POLICIES" "$BACKUP_DIR/policies.json.before-filter"
  python3 - "$POLICIES" <<'EOF'
import json, sys
path = sys.argv[1]
with open(path, encoding="utf-8") as f:
    data = json.load(f)
policies = {**data["policies"],
            "DNSOverHTTPS": {"Enabled": False, "Locked": True},
            "BlockAboutConfig": True}
with open(path, "w", encoding="utf-8") as f:
    json.dump({**data, "policies": policies}, f, indent=2)
EOF
}

undo() {
  rm -f "$RESOLVED_CONF" "$NM_CONF"
  [ -f "$BACKUP_DIR/policies.json.before-filter" ] && cp "$BACKUP_DIR/policies.json.before-filter" "$POLICIES"
  systemctl restart systemd-resolved
  systemd-run --collect bash -c "sleep 2; systemctl restart NetworkManager"
}

if [ "${1:-}" = "--undo" ]; then undo; echo "filter removed"; exit 0; fi
apply_firefox
apply_network
echo "filter applied"
