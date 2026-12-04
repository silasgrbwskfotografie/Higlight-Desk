# Highlight Desk

Alle Teile von Highlight Desk an einem Ort, für die Weiterarbeit mit Claude Code.
Details zu Aufbau, Regeln und fehlenden Quellen stehen in `CLAUDE.md`.

## Downloads (immer die neueste Version)

**[Alle Programme herunterladen](https://github.com/silasgrbwskfotografie/Higlight-Desk/releases/tag/aktuell)**

Bei jedem Push auf `main` baut GitHub das geänderte Programm neu und ersetzt die alte Datei im Release "aktuell":
Hauptprogramm (ZIP), Viewer (Portable + Setup), Cam (Sender + Empfänger Setup), Training App (APK).
Von Hand neu bauen: auf GitHub unter Actions den Workflow wählen und "Run workflow" klicken.

Lokal in den Ordner `dist/` holen: `Neueste-Versionen-holen.ps1` ausführen (lädt nur, was sich geändert hat).

Nicht dabei: Highlight Desk Setup exe, hd-tls.exe und Viewer Creator, weil deren Quellcode fehlt (siehe `CLAUDE.md`).

## Loslegen

1. Claude Code in diesem Ordner starten (Terminal: `cd "%USERPROFILE%\Documents\GitHub\Higlight-Desk"` und dann `claude`,
   oder in der Claude Desktop App unter Code diesen Ordner wählen).
2. Beim ersten Mal Claude Code bitten: "Committe alle Dateien und pushe sie nach GitHub."
3. Pro Projektteil eine eigene Sitzung nutzen. Jeder Ordner hat (bald) seine eigene `CLAUDE.md`.

## Testen ohne Installation

```
cd desk
copy config.example.json config.json
python start.py
```
Danach im Browser `http://localhost:8765` öffnen.
