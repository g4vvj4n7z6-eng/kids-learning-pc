#!/bin/bash
# Light, large main menu for the children's Cinnamon desktop.
#
# Cinnamon 6.6 rebuilt its menu with new "appmenu-*" parts. The MacTahoe theme predates them, so Cinnamon's
# built-in DARK styles show through (dark sidebar, dark highlight, dark search box: dark text on dark grey).
# This makes theme "MacTahoe-Light-Kids" = MacTahoe-Light-solid's Cinnamon part + light appmenu styles, switches
# the Cinnamon theme to it, and sizes the menu to 75% of the screen with bigger icons.
# Run on the computer as `user`. --undo goes back to MacTahoe-Light and the old menu size.
set -eu
SRC=$HOME/.themes/MacTahoe-Light-solid
DST=$HOME/.themes/MacTahoe-Light-Kids
MENU_JSON=$HOME/.config/cinnamon/spices/menu@cinnamon.org/0.json
BACKUP=$HOME/setup/menu-backup/menu-0.json.before-light
export DISPLAY=:0 XAUTHORITY=$HOME/.Xauthority DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus

set_menu() {  # popup-width popup-height app-icon category-icon sidebar-icon
  python3 - "$MENU_JSON" "$@" <<'EOF'
import json, sys
path, width, height, app_icon, cat_icon, side_icon = sys.argv[1], *map(int, sys.argv[2:])
data = json.load(open(path))
for key, value in {"popup-width": width, "popup-height": height, "application-icon-size": app_icon,
                   "category-icon-size": cat_icon, "sidebar-icon-size": side_icon,
                   "symbolic-category-icons": False, "sidebar-max-width": 240}.items():
    data[key]["value"] = value
json.dump(data, open(path, "w"), indent=4)
EOF
}

if [ "${1:-}" = "--undo" ]; then
  gsettings set org.cinnamon.theme name MacTahoe-Light
  [ -f "$BACKUP" ] && cp "$BACKUP" "$MENU_JSON"
  sudo -n rm -f /etc/apt/apt.conf.d/99-wide-menu /usr/local/bin/wide-menu-patch
  rm -rf "$HOME/.local/share/cinnamon/applets/menu@cinnamon.org"
  dbus-send --session --dest=org.Cinnamon /org/Cinnamon org.Cinnamon.ReloadXlet string:menu@cinnamon.org string:APPLET
  echo "undone"; exit 0
fi

read -r SCREEN_W SCREEN_H < <(xrandr --current | awk '/\*/{split($1, a, "x"); print a[1], a[2]; exit}')
WIDTH=$((SCREEN_W * 3 / 4)); HEIGHT=$((SCREEN_H * 3 / 4))

rm -rf "$DST"; mkdir -p "$DST"
cp -r "$SRC/cinnamon" "$DST/"
cat > "$DST/index.theme" <<EOF
[Desktop Entry]
Type=X-GNOME-Metatheme
Name=MacTahoe-Light-Kids
Comment=MacTahoe-Light-solid with a light, readable Cinnamon 6.6 menu
EOF
cat >> "$DST/cinnamon/cinnamon.css" <<'EOF'

/* ---- Light Cinnamon 6.6 menu (appmenu-*): without these, Cinnamon's built-in dark styles show through ---- */
/* layout (spacing, round buttons) */
.appmenu-category-button, .appmenu-category-button-selected, .appmenu-category-button-greyed,
.appmenu-application-button, .appmenu-application-button-selected, .appmenu-sidebar-button { padding: 7px 8px; spacing: 8px; border-radius: 8px; }
.appmenu-background .popup-menu-content { padding: 0; }
.appmenu-main-box { spacing: 10px; }
.appmenu-right-box { spacing: 8px; padding: 12px; }
.appmenu-categories-applications-box { spacing: 15px; }
.appmenu-search-box { spacing: 10px; }
.appmenu-sidebar { padding: 12px 0; border-radius: 16px 0 0 16px; border-right-width: 1px; }
.appmenu-sidebar-button { margin: 0 10px; }
.appmenu-system-box { spacing: 12px; }
.appmenu-system-button { padding: 10px; border: 1px solid #c8ced6; border-radius: 9999px; }
#appmenu-search-entry { min-height: 26px; border-radius: 8px; padding: 6px 10px; }
.appmenu-search-entry-icon { icon-size: 1.2em; }
/* colours */
.appmenu-sidebar { background-color: #eef1f6; border-color: #d3d8df; color: #1e1e1e; }
.appmenu-sidebar-user-box, .appmenu-sidebar-user-box StLabel { color: #1e1e1e; }
.appmenu-sidebar-button { color: #1e1e1e; }
.appmenu-sidebar-button:hover { background-color: #dce6f4; border-color: #c9d3e0; }
.appmenu-system-button, .appmenu-sidebar .appmenu-system-button { background-color: #e1e6ed; border-color: #c8ced6; color: #242424; }
.appmenu-system-button-lock:hover, .appmenu-system-button-logout:hover,
.appmenu-sidebar .appmenu-system-button-lock:hover, .appmenu-sidebar .appmenu-system-button-logout:hover { background-color: #cfd8e5; }
.appmenu-system-button-shutdown, .appmenu-sidebar .appmenu-system-button-shutdown { background-color: #e0313d; color: #ffffff; }
.appmenu-system-button-shutdown:hover, .appmenu-sidebar .appmenu-system-button-shutdown:hover { background-color: #c8242f; }
.appmenu-category-button, .appmenu-application-button { color: #1e1e1e; }
.appmenu-category-button:hover { background-color: #e3ecf8; }
.appmenu-category-button-selected { background-color: #0088ff; color: #ffffff; }
.appmenu-category-button-greyed { color: #8a8a8a; }
.appmenu-category-button-label { font-size: 1.1em; }
.appmenu-application-button-label { font-size: 1.1em; }
.appmenu-application-button-description { color: #555555; }
.appmenu-application-button-selected { background-color: #0088ff; color: #ffffff; }
.appmenu-application-button-selected .appmenu-application-button-description { color: #eaf4ff; }
#appmenu-search-entry { background-color: #ffffff; color: #1e1e1e; border: 1px solid #c8ced6; caret-color: #1e1e1e; selected-color: #ffffff; selection-background-color: #0088ff; font-size: 1.1em; }
#appmenu-search-entry:focus { background-color: #ffffff; color: #1e1e1e; border-color: #0088ff; }
#appmenu-search-entry StLabel.hint-text { color: rgba(0, 0, 0, 0.45); }
.appmenu-search-entry-icon { color: #555555; }
EOF

# Cinnamon caps the menu at 900 px wide; a user copy of the menu applet (refreshed after every apt run by
# /usr/local/bin/wide-menu-patch, see wide_menu_patch.sh) lifts the cap. Applied by reloading just the applet.
sudo -n install -m 755 "$HOME/setup/wide_menu_patch.sh" /usr/local/bin/wide-menu-patch
echo 'DPkg::Post-Invoke { "/usr/local/bin/wide-menu-patch || true"; };' | sudo -n tee /etc/apt/apt.conf.d/99-wide-menu >/dev/null
sudo -n /usr/local/bin/wide-menu-patch

mkdir -p "$(dirname "$BACKUP")"
[ -f "$BACKUP" ] || cp "$MENU_JSON" "$BACKUP"
set_menu "$WIDTH" "$HEIGHT" 48 24 32
gsettings set org.cinnamon.theme name MacTahoe-Light-Kids
dbus-send --session --dest=org.Cinnamon /org/Cinnamon org.Cinnamon.ReloadXlet string:menu@cinnamon.org string:APPLET
echo "menu ${WIDTH}x${HEIGHT}, theme $(gsettings get org.cinnamon.theme name)"
