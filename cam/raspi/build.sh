#!/bin/sh
# Baut das Paket für den Raspberry Pi (linux/arm64) nach cam/raspi/dist/.
# Braucht nur Go (läuft auch unter Git Bash auf Windows).
set -e
cd "$(dirname "$0")"
VERSION=$(grep 'Version       =' ../src/core/proto.go | sed 's/.*"\(.*\)".*/\1/')
OUT=dist/hdcam-raspi
rm -rf dist
mkdir -p "$OUT"
# arm64 für den Pi, amd64 für Tests auf einem PC oder in einer VM mit Ubuntu
for ARCH in arm64 amd64; do
	(cd ../src && CGO_ENABLED=0 GOOS=linux GOARCH=$ARCH GOFLAGS=-mod=mod \
		go build -trimpath -ldflags "-s -w" -o ../raspi/$OUT/hdcam-raspi-$ARCH ./cmd/raspi)
done
cp install.sh start-desktop.sh hdcam-raspi.service hdcam-raspi.conf Anleitung.md ../src/assets/kein-signal.png "$OUT/"
PY=python3; $PY -c "" 2>/dev/null || PY=python
"$PY" - "$VERSION" <<'PY'
import os, sys, zipfile
name = "dist/Highlight-Desk-Cam-Raspi-%s.zip" % sys.argv[1]
with zipfile.ZipFile(name, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir("dist/hdcam-raspi")):
        zi = zipfile.ZipInfo("hdcam-raspi/" + f)
        zi.external_attr = (0o755 if f.startswith("hdcam-raspi-") or f in ("install.sh", "start-desktop.sh") else 0o644) << 16
        zi.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(zi, open("dist/hdcam-raspi/" + f, "rb").read())
print(name)
PY
echo "Raspberry Pi Paket $VERSION gebaut"
