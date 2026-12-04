#!/bin/bash
# Baut den Highlight Desk Viewer Creator: exe, Setup und ZIP nach ../dist/
# Benötigt: Go (1.22+), NSIS (makensis), Netz beim ersten Lauf für das Symbol Werkzeug rsrc.
set -euo pipefail
cd "$(dirname "$0")"
VERSION=$(grep 'const Version' main.go | sed 's/.*"\(.*\)".*/\1/')
OUT="../dist"
MAKENSIS="${MAKENSIS:-makensis}"
command -v "$MAKENSIS" >/dev/null || MAKENSIS="/c/Program Files (x86)/NSIS/makensis.exe"

go test ./...
GOOS=windows GOARCH=amd64 go run github.com/akavel/rsrc@v0.10.2 -manifest assets/app.manifest -ico assets/icon.ico -arch amd64 -o rsrc_windows_amd64.syso
mkdir -p build "$OUT"
GOOS=windows GOARCH=amd64 go build -trimpath -ldflags "-s -w -H windowsgui" -o build/Highlight-Desk-Viewer-Creator.exe .

"$MAKENSIS" -V2 -DVERSION="$VERSION" -DOUTDIR="$OUT" installer.nsi

# ZIP: Setup + Update_Log + LIESMICH
ZIP="$OUT/Highlight-Desk-Viewer-Creator-Setup-$VERSION.zip"
rm -f "$ZIP"
powershell.exe -NoProfile -Command "Compress-Archive -Path '$OUT/Highlight-Desk-Viewer-Creator-Setup-$VERSION.exe','Update_Log.txt','LIESMICH.txt' -DestinationPath '$ZIP'"
cp Update_Log.txt "$OUT/"
echo "Version $VERSION gebaut"
ls -la "$OUT"
