#!/usr/bin/env bash
# Build dist/dbhouse_<version>_all.deb
#
#   packaging/build-deb.sh
#
# Override the maintainer shown in the package with:
#   DEB_MAINTAINER="Your Name <you@example.com>" packaging/build-deb.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_ID="io.github.m_n_sakib_dev.DBHouse"
PKG="dbhouse"
VERSION="$(PYTHONPATH="$ROOT/src" python3 -c 'import dbhouse; print(dbhouse.__version__)')"
MAINTAINER="${DEB_MAINTAINER:-Md Nazmul Sakib <m-n-sakib-dev@users.noreply.github.com>}"
DIST="$ROOT/dist"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
P="$STAGE/$PKG"

echo "==> Building $PKG $VERSION"

# --- files ------------------------------------------------------------------
install -d "$P/usr/bin" "$P/usr/share/$PKG" "$P/usr/share/applications" "$P/usr/share/metainfo" \
           "$P/usr/share/icons/hicolor/scalable/apps" "$P/usr/share/icons/hicolor/symbolic/apps" \
           "$P/usr/share/doc/$PKG" "$P/usr/share/man/man1" "$P/DEBIAN"

cp -r "$ROOT/src/dbhouse" "$P/usr/share/$PKG/"
find "$P/usr/share/$PKG" -name '__pycache__' -prune -exec rm -rf {} +
find "$P/usr/share/$PKG" -type f -exec chmod 644 {} +
find "$P/usr/share/$PKG" -type d -exec chmod 755 {} +

cat > "$P/usr/bin/dbhouse" <<'EOF'
#!/bin/sh
export PYTHONPATH="/usr/share/dbhouse${PYTHONPATH:+:$PYTHONPATH}"
exec /usr/bin/python3 -m dbhouse "$@"
EOF
chmod 755 "$P/usr/bin/dbhouse"

install -m 644 "$ROOT/data/$APP_ID.desktop"      "$P/usr/share/applications/"
install -m 644 "$ROOT/data/$APP_ID.metainfo.xml" "$P/usr/share/metainfo/"
install -m 644 "$ROOT/data/icons/hicolor/scalable/apps/$APP_ID.svg" \
               "$P/usr/share/icons/hicolor/scalable/apps/"
install -m 644 "$ROOT/data/icons/hicolor/symbolic/apps/$APP_ID-symbolic.svg" \
               "$P/usr/share/icons/hicolor/symbolic/apps/"
for png in "$ROOT"/data/icons/hicolor/*x*/apps/"$APP_ID.png"; do
  size="$(basename "$(dirname "$(dirname "$png")")")"
  install -D -m 644 "$png" "$P/usr/share/icons/hicolor/$size/apps/$APP_ID.png"
done

install -m 644 "$ROOT/packaging/debian/copyright" "$P/usr/share/doc/$PKG/copyright"
gzip -9n < "$ROOT/packaging/debian/changelog" > "$P/usr/share/doc/$PKG/changelog.gz"
gzip -9n < "$ROOT/packaging/dbhouse.1" > "$P/usr/share/man/man1/dbhouse.1.gz"
chmod 644 "$P/usr/share/doc/$PKG/"* "$P/usr/share/man/man1/"*

# --- control ----------------------------------------------------------------
for script in postinst prerm; do
  install -m 755 "$ROOT/packaging/debian/$script" "$P/DEBIAN/$script"
done

INSTALLED_SIZE="$(du -sk --exclude=DEBIAN "$P" | cut -f1)"
sed -e "s|@VERSION@|$VERSION|" \
    -e "s|@MAINTAINER@|$MAINTAINER|" \
    -e "s|@INSTALLED_SIZE@|$INSTALLED_SIZE|" \
    "$ROOT/packaging/debian/control.in" > "$P/DEBIAN/control"

(cd "$P" && find usr -type f -exec md5sum {} + | sort -k2) > "$P/DEBIAN/md5sums"
chmod 644 "$P/DEBIAN/control" "$P/DEBIAN/md5sums"

# --- build ------------------------------------------------------------------
mkdir -p "$DIST"
OUT="$DIST/${PKG}_${VERSION}_all.deb"
dpkg-deb --root-owner-group -Zxz --build "$P" "$OUT" >/dev/null
echo "==> $OUT ($(du -h "$OUT" | cut -f1))"

if command -v lintian >/dev/null; then
  echo "==> lintian"
  lintian --info "$OUT" || true
fi
