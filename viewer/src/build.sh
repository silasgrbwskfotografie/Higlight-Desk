#!/bin/bash
# Baut Highlight Desk Viewer: portable Exe und Installer
# Benötigt: Electron für Windows als ZIP (ELECTRON_ZIP) und NSIS (TOOLS/nsis)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
# NSIS: entweder TOOLS (Ordner mit nsis/) oder MAKENSIS (z. B. /usr/bin/makensis aus apt)
MAKENSIS="${MAKENSIS:-${TOOLS:?TOOLS oder MAKENSIS setzen}/nsis/linux/makensis}"
export NSISDIR="${NSISDIR:-${TOOLS:+$TOOLS/nsis}}"
[ -n "$NSISDIR" ] || unset NSISDIR
ELECTRON_ZIP="${ELECTRON_ZIP:?ELECTRON_ZIP fehlt}"
VERSION=$(python3 -c "import json;print(json.load(open('$ROOT/package.json'))['version'])")
APP="Highlight Desk Viewer"
STAGE="$ROOT/dist/stage"
OUT="$ROOT/dist"

rm -rf "$STAGE" && mkdir -p "$STAGE"
unzip -q "$ELECTRON_ZIP" -d "$STAGE"
mv "$STAGE/electron.exe" "$STAGE/$APP.exe"
rm -f "$STAGE/resources/default_app.asar"
mkdir -p "$STAGE/resources/app/build" "$STAGE/resources/app/renderer"
cp "$ROOT/main.js" "$ROOT/preload.js" "$ROOT/zip.js" "$ROOT/update.js" "$ROOT/package.json" "$STAGE/resources/app/"
cp "$ROOT/renderer/"* "$STAGE/resources/app/renderer/"
cp "$ROOT/build/icon.png" "$STAGE/resources/app/build/"
cp "$ROOT/build/icon.ico" "$STAGE/icon.ico"
cp "$ROOT/Update_Log.txt" "$ROOT/LIESMICH.txt" "$STAGE/"

# Portable Exe und Installer
cd "$ROOT"
"$MAKENSIS" -V2 -DVERSION="$VERSION" -DSTAGE="$STAGE" -DOUTDIR="$OUT" portable.nsi
"$MAKENSIS" -V2 -DVERSION="$VERSION" -DSTAGE="$STAGE" -DOUTDIR="$OUT" installer.nsi

cp "$ROOT/Update_Log.txt" "$OUT/"
ls -la "$OUT"
