#!/usr/bin/env bash
# Remove DB House. Your databases (Docker containers and volumes) and settings are kept.
#
#   ./uninstall.sh                         remove the per-user install
#   sudo PREFIX=/usr/local ./uninstall.sh  remove a system-wide install
set -euo pipefail

APP_ID="io.github.m_n_sakib_dev.DBHouse"
PREFIX="${PREFIX:-$HOME/.local}"

rm -rf "$PREFIX/share/dbhouse"
rm -f  "$PREFIX/bin/dbhouse" \
       "$PREFIX/share/applications/$APP_ID.desktop" \
       "$PREFIX/share/metainfo/$APP_ID.metainfo.xml" \
       "$PREFIX/share/icons/hicolor/scalable/apps/$APP_ID.svg" \
       "$PREFIX/share/icons/hicolor/symbolic/apps/$APP_ID-symbolic.svg" \
       "$PREFIX"/share/icons/hicolor/*x*/apps/"$APP_ID.png" \
       "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/$APP_ID.Autostart.desktop"
update-desktop-database "$PREFIX/share/applications" >/dev/null 2>&1 || true
# Rebuild the icon cache so it no longer lists the removed icons. A stale cache
# here hides the icon of a DB House installed from the .deb.
if [ -f "$PREFIX/share/icons/hicolor/icon-theme.cache" ]; then
  gtk-update-icon-cache -q -t -f "$PREFIX/share/icons/hicolor" >/dev/null 2>&1 || true
fi

echo "DB House was removed."
echo "Kept: settings in ~/.config/dbhouse and your databases in Docker."
echo "To delete those too:"
echo "  docker rm -f \$(docker ps -aq --filter label=dbhouse.managed=1)"
echo "  docker volume rm \$(docker volume ls -q --filter name=dbhouse-)"
echo "  rm -rf ~/.config/dbhouse"
