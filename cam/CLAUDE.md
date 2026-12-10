# Highlight-Desk Cam: Hinweise für Claude Code

Gilt zusätzlich zur `CLAUDE.md` im Wurzelordner. Überblick und Bauen: `README.md`.

- Version nur in `src/core/proto.go` (`Version`). `build.sh`, `raspi/build.sh` und der
  Release-Workflow lesen sie dort.
- Update_Log immer doppelt pflegen: `docs/Update_Log.md` (Markdown, wird Release-Text) und
  `src/dist/Update_Log.txt` (mit BOM, liegt im Setup).
- Tests: `cd src && go test ./core ./cmd/raspi ./gui` (gui nur unter Windows). Updates werden mit
  einem nachgebauten GitHub getestet (`HDCAM_UPDATE_API=http://127.0.0.1:PORT`), immer an einer
  Kopie des Programms, nie am Arbeitsordner. Für die Windows-Programme dabei `LOCALAPPDATA` auf
  einen Testordner setzen, sonst werden die echten Einstellungen überschrieben.
  `HDCAM_UPDATE_NOADMIN=1` startet das Setup ohne Admin-Abfrage (nur für Tests).

## Update veröffentlichen

1. Version erhöhen, beide Update_Logs ergänzen, committen, nach `main` pushen.
2. **Den Tag `cam-vX.Y.Z` nie selbst setzen.** Silas um Freigabe fragen: Ein Tag baut über
   `.github/workflows/cam-release.yml` sofort das Release, und alle Geräte bieten es an.
3. Nach der Freigabe: `git tag cam-vX.Y.Z` und `git push origin cam-vX.Y.Z`, dann prüfen, dass
   der Workflow grün ist und das Release fünf Anhänge hat (zwei Setups, zwei Pi-Programme, Pi-ZIP).
