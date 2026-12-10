# Highlight Desk Viewer: Hinweise für Claude Code

Gilt zusätzlich zur `CLAUDE.md` im Wurzelordner. Erst `README.md` und `docs/Entwicklung.md` lesen.

- Quellcode in `src/`, Electron ohne npm-Pakete, eigene NSIS-Skripte (`portable.nsi`, `installer.nsi`), Bau mit `src/build.sh`.
- Version steht in `src/package.json`. Bei jeder Version: `src/Update_Log.txt` (oben), `docs/CHANGELOG.md`, Dateinamen in `README.md`, `docs/Kurzanleitung.md`, `src/LIESMICH.txt`.
- Neue Datei im Hauptprozess? In `build.sh` bei den kopierten Dateien ergänzen.
- Kundentexte ohne Gedankenstriche.

## Update veröffentlichen

1. Version in `src/package.json` erhöhen, Update_Log und CHANGELOG pflegen.
2. Testen: `python tests/fake_github.py 8799` im Hintergrund, dann `node tests/update_test.js src 8799` (aus `viewer/`).
3. Commit und Push nach `main`.
4. **Den Tag `viewer-vX.Y.Z` nie selbst setzen.** Silas fragen: Ein Tag geht über das Release sofort an alle installierten Viewer.
5. Nach Freigabe: `git tag viewer-vX.Y.Z` und `git push origin viewer-vX.Y.Z`. Der Workflow `.github/workflows/viewer-release.yml` baut und legt das Release an. Tag und `package.json` müssen gleich sein.
