#!/usr/bin/env bash
# Baut Media-Leecher-<version>-x86_64.AppImage (laeuft in GitHub Actions, ubuntu-latest).
# Grundlage: fertige Python-AppImage von niess/python-appimage, dazu App und Pakete.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
VERSION="$(cat "$ROOT/VERSION")"
WORK="$ROOT/build/appimage"
rm -rf "$WORK" && mkdir -p "$WORK" && cd "$WORK"

gh release download python3.12 --repo niess/python-appimage \
  --pattern 'python3.12*-cp312-cp312-manylinux2014_x86_64.AppImage' --output python.AppImage
chmod +x python.AppImage
./python.AppImage --appimage-extract >/dev/null
APPDIR="$WORK/squashfs-root"
PY="$(ls "$APPDIR"/opt/python3*/bin/python3.[0-9]* | grep -v config | head -n 1)"

"$PY" -m pip install --no-cache-dir --upgrade -r "$ROOT/requirements.txt"

mkdir -p "$APPDIR/opt/media-leecher"
tar -C "$ROOT" --exclude=.git --exclude=.github --exclude=build --exclude=packaging --exclude=dist \
  --exclude=__pycache__ --exclude=.venv --exclude=Dockerfile --exclude=docker-compose.yml -cf - . \
  | tar -C "$APPDIR/opt/media-leecher" -xf -

# Eigener Starter, Desktop-Datei und Symbol statt derer von Python
rm -f "$APPDIR"/*.desktop "$APPDIR"/*.png "$APPDIR"/.DirIcon "$APPDIR"/usr/share/applications/*.desktop 2>/dev/null || true
# AppRun der Python-AppImage ist ein Symlink auf python: erst entfernen, sonst wird python ueberschrieben
rm -f "$APPDIR/AppRun"
cp "$ROOT/packaging/appimage/AppRun" "$APPDIR/AppRun" && chmod +x "$APPDIR/AppRun"
cp "$ROOT/app/static/icon-512.png" "$APPDIR/media-leecher.png"
cp "$ROOT/app/static/icon-512.png" "$APPDIR/.DirIcon"
cat >"$APPDIR/media-leecher.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Media-Leecher
Comment=Links von Instagram, Facebook, X & Co. einfügen und Medien aufs Handy laden
Exec=AppRun
Icon=media-leecher
Terminal=true
Categories=Network;AudioVideo;
DESK

chmod -R a+rX "$APPDIR"

gh release download continuous --repo AppImage/appimagetool --pattern 'appimagetool-x86_64.AppImage' --output appimagetool
chmod +x appimagetool
mkdir -p "$ROOT/dist"
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 ./appimagetool --no-appstream "$APPDIR" "$ROOT/dist/Media-Leecher-$VERSION-x86_64.AppImage"
ls -la "$ROOT/dist"
