#!/bin/bash
# Legt Dateien in das GitHub Release "aktuell" und entfernt dort vorher die alten Dateien desselben Programms.
# Aufruf: release-hochladen.sh <Namensanfang> <Datei>...   (z. B. Highlight-Desk-Viewer- dist/*.exe)
set -euo pipefail
PREFIX="$1"; shift
TAG=aktuell
# Mehrere Workflows können gleichzeitig laufen: wer zuerst kommt, legt das Release an.
gh release view "$TAG" >/dev/null 2>&1 || gh release create "$TAG" --title "Aktuelle Versionen" \
  --notes "Hier liegt von jedem Programm immer die neueste Version. Wird bei jedem Push auf main automatisch erneuert." --latest \
  || gh release view "$TAG" >/dev/null
gh release view "$TAG" --json assets -q '.assets[].name' | while IFS= read -r a; do
  case "$a" in "$PREFIX"*) gh release delete-asset "$TAG" "$a" -y ;; esac
done
gh release upload "$TAG" "$@" --clobber
