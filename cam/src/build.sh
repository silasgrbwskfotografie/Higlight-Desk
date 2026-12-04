#!/bin/sh
set -e
cd "$(dirname "$0")"
FFLATEST=$(cat third_party/ffmpeg/latest/version.txt)
VERSION=$(grep 'Version       =' core/proto.go | sed 's/.*"\(.*\)".*/\1/')
export GOPROXY=direct GOSUMDB=off GOFLAGS=-mod=mod GOOS=windows GOARCH=amd64
~/go/bin/rsrc -manifest assets/app.manifest -ico assets/sender.ico -arch amd64 -o cmd/sender/rsrc_windows_amd64.syso
~/go/bin/rsrc -manifest assets/app.manifest -ico assets/receiver.ico -arch amd64 -o cmd/receiver/rsrc_windows_amd64.syso
go build -trimpath -ldflags "-s -w -H windowsgui" -o "build/Highlight-Desk Cam Sender.exe" ./cmd/sender
go build -trimpath -ldflags "-s -w -H windowsgui" -o "build/Highlight-Desk Cam Empfaenger.exe" ./cmd/receiver
python3 - <<'PY'
for f in ("dist/Anleitung.txt", "dist/Update_Log.txt"):
    b = open(f, "rb").read()
    if not b.startswith(b"\xef\xbb\xbf"):
        open(f, "wb").write(b"\xef\xbb\xbf" + b)
PY
cd installer
makensis -V2 -DCOMP=Sender -DOTHER=Empfaenger "-DEXE=Highlight-Desk Cam Sender.exe" -DICON=../assets/sender.ico -DVERSION=$VERSION -DFFLATEST=$FFLATEST setup.nsi
makensis -V2 -DCOMP=Empfaenger -DOTHER=Sender "-DEXE=Highlight-Desk Cam Empfaenger.exe" -DICON=../assets/receiver.ico -DVERSION=$VERSION -DFFLATEST=$FFLATEST setup.nsi
cd ..
echo "Version $VERSION gebaut"
ls -la dist
