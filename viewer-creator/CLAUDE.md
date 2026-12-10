# Viewer Creator: Hinweise für Claude Code

Zuerst `README.md` hier lesen (Aufbau, Bauen, Update veröffentlichen). Es gelten die Regeln aus der `CLAUDE.md` im Wurzelordner.

- Quelle in `src/` (Go, nur Standardbibliothek, Oberfläche `src/web/index.html`). Version steht in `src/main.go`.
- Tests: `cd viewer-creator/src && go test ./...`. Bauen: `bash viewer-creator/src/build.sh` (Go und NSIS nötig).
- Updates: Tag `creator-vX.Y.Z` löst den Release Workflow aus. **Den Tag nie ohne Freigabe von Silas setzen.**
- Update Funktion nur an einer Kopie testen (`HD_UPDATE_API`, `HD_NO_BROWSER`), sie installiert in den Ordner der laufenden exe.

## Update veröffentlichen

Der Creator sucht selbst nach Releases mit Tag `creator-vX.Y.Z` (Präfix nur für den Viewer Creator).

1. In `src/main.go` die Version erhöhen (`var Version = "X.Y.Z"`) und oben in `src/Update_Log.txt` eintragen.
2. Tests laufen lassen (`cd viewer-creator/src && go test ./...`), committen, nach `main` pushen.
3. Erst nach Freigabe von Silas den Tag setzen: `git tag creator-vX.Y.Z` und `git push origin creator-vX.Y.Z`.
   Ein Tag geht sofort an alle installierten Creator.
4. Der Workflow `.github/workflows/viewer-creator-release.yml` baut Setup und ZIP und legt das Release an.
   Er bricht ab, wenn Tag und Version in `main.go` nicht zusammenpassen. Danach im Release prüfen, dass
   `Highlight-Desk-Viewer-Creator-Setup-X.Y.Z.exe` dranhängt (genau dieser Name wird geladen).

Testen ohne echtes GitHub: Umgebungsvariable `HD_UPDATE_API=http://127.0.0.1:PORT` zeigt auf einen nachgebauten
Server mit `/repos/silasgrbwskfotografie/Higlight-Desk/releases`. `HD_NO_BROWSER=1` startet ohne Fenster.
Immer an einer Kopie testen, das Update installiert in den Ordner der laufenden exe.
