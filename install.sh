#!/usr/bin/env bash
# Install DB House.
#
#   ./install.sh                        install for the current user (~/.local)
#   sudo PREFIX=/usr/local ./install.sh install for all users
set -euo pipefail

APP_ID="io.github.m_n_sakib_dev.DBHouse"
PREFIX="${PREFIX:-$HOME/.local}"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

LIB_DIR="$PREFIX/share/dbhouse"
BIN_DIR="$PREFIX/bin"
APPS_DIR="$PREFIX/share/applications"
META_DIR="$PREFIX/share/metainfo"
ICON_DIR="$PREFIX/share/icons/hicolor"

info() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33mwarning:\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }

# --- requirements ----------------------------------------------------------
command -v python3 >/dev/null || die "python3 is required"
python3 - <<'EOF' || die "GTK 4 and libadwaita (>= 1.5) Python bindings are required.
  Debian/Ubuntu: sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
  Fedora:        sudo dnf install python3-gobject gtk4 libadwaita
  Arch:          sudo pacman -S python-gobject gtk4 libadwaita"
import sys, gi
gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
from gi.repository import Adw
sys.exit(0 if (Adw.get_major_version(), Adw.get_minor_version()) >= (1, 5) else 1)
EOF
command -v docker >/dev/null || warn "Docker is not installed. DB House needs it to run databases."
if command -v docker >/dev/null && ! id -nG | tr ' ' '\n' | grep -qx docker; then
  warn "You are not in the 'docker' group. Run: sudo usermod -aG docker \$USER  (then log out and in)"
fi

# --- install ---------------------------------------------------------------
info "Installing to $PREFIX"
rm -rf "$LIB_DIR/dbhouse"
mkdir -p "$LIB_DIR" "$BIN_DIR" "$APPS_DIR" "$META_DIR" \
         "$ICON_DIR/scalable/apps" "$ICON_DIR/symbolic/apps"
cp -r "$SRC/src/dbhouse" "$LIB_DIR/"
find "$LIB_DIR/dbhouse" -name '__pycache__' -prune -exec rm -rf {} +

cat > "$BIN_DIR/dbhouse" <<EOF
#!/bin/sh
export PYTHONPATH="$LIB_DIR\${PYTHONPATH:+:\$PYTHONPATH}"
exec python3 -m dbhouse "\$@"
EOF
chmod 755 "$BIN_DIR/dbhouse"

sed "s|^Exec=dbhouse|Exec=$BIN_DIR/dbhouse|" "$SRC/data/$APP_ID.desktop" > "$APPS_DIR/$APP_ID.desktop"
install -m 644 "$SRC/data/$APP_ID.metainfo.xml" "$META_DIR/"
install -m 644 "$SRC/data/icons/hicolor/scalable/apps/$APP_ID.svg" "$ICON_DIR/scalable/apps/"
install -m 644 "$SRC/data/icons/hicolor/symbolic/apps/$APP_ID-symbolic.svg" "$ICON_DIR/symbolic/apps/"
for png in "$SRC"/data/icons/hicolor/*x*/apps/"$APP_ID.png"; do
  size="$(basename "$(dirname "$(dirname "$png")")")"
  install -D -m 644 "$png" "$ICON_DIR/$size/apps/$APP_ID.png"
done

update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
# Only refresh a cache that already exists. Creating one in ~/.local would make
# it stale (and hide the icon) as soon as these files are removed.
if [ -f "$ICON_DIR/icon-theme.cache" ]; then
  gtk-update-icon-cache -q -t -f "$ICON_DIR" >/dev/null 2>&1 || true
fi

# Keep an existing "Start on login" entry pointing at the new location.
AUTOSTART="${XDG_CONFIG_HOME:-$HOME/.config}/autostart/$APP_ID.Autostart.desktop"
[ -f "$AUTOSTART" ] && sed -i "s|^Exec=.*|Exec=$BIN_DIR/dbhouse --autostart|" "$AUTOSTART"

info "Done. Open \"DB House\" from your app menu, or run: dbhouse"
case ":$PATH:" in *":$BIN_DIR:"*) ;; *) warn "$BIN_DIR is not in your PATH (the app menu entry still works)";; esac
