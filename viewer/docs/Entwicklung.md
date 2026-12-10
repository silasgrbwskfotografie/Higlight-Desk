# Entwicklung · Highlight Desk Viewer

Technische Notizen zu Aufbau, Bauen und Testen. Stand Version 3.1.0.


## Aufbau

Der Viewer ist eine Electron-Anwendung (Electron 39.2.0, Windows x64). Es gibt keine Abhängigkeiten aus npm, alles steckt in den Dateien unter `Quellcode/`.

| Datei | Aufgabe |
|---|---|
| `main.js` | Hauptprozess: Fenster, Dateien öffnen und speichern, Video und Spieldatei im Ordner finden, ZIP-Pakete entpacken, zuletzt geöffnete Spiele, Einstellungen, Zustimmungen zum Nutzungshinweis, Schutz vor ungespeicherten Änderungen beim Schließen |
| `preload.js` | sichere Brücke zwischen Oberfläche und Hauptprozess (`window.api`) |
| `update.js` | Update über GitHub Releases: neuestes Release mit Tag `viewer-v`, Download und Prüfung des Setups (Name, Größe, Exe-Kopf). Nur Node, ohne Electron testbar |
| `zip.js` | eigener ZIP-Entpacker ohne Zusatzpakete: Stored und Deflate, ZIP64 (Videos über 4 GB), Datenbeschreiber, UTF-8 und CP437 Dateinamen, Schutz vor Pfaden außerhalb des Zielordners |
| `renderer/index.html` | Aufbau der Oberfläche |
| `renderer/styles.css` | Design wie das Highlight Desk (Farben aus der Trainer-Seite) |
| `renderer/app.js` | gesamte Logik der Oberfläche: Einlesen aller Formate, Szenenliste, Zeitleiste, Wiedergabe, Einzelbild, Zoom, Zeichnen, Dialoge, Tastenkürzel, Speichern |
| `renderer/nutzungshinweis.js` | Nutzungshinweis als eigenständiges Modul (auch in einer reinen HTML-Seite nutzbar) |
| `renderer/silas-logo.png` | Logo silasgrbwsk. Fotografie |
| `build/icon.ico`, `build/icon.png` | Highlight-Desk-Icon |
| `portable.nsi` | NSIS-Skript für die portable Exe |
| `installer.nsi` | NSIS-Skript für den Installer |
| `build.sh` | baut beide Exe-Dateien |
| `LIESMICH.txt`, `Update_Log.txt` | werden mit ausgeliefert |
| `NUTZUNGSHINWEIS.txt` | Vorlage für den Paketordner |


## Daten auf dem Rechner des Nutzers

Alles im Benutzerordner `%APPDATA%\Highlight Desk Viewer`:

| Datei / Ordner | Inhalt |
|---|---|
| `einstellungen.json` | Vorlauf, Szenenlänge, Autoplay, Lautstärke, Farbe und Stärke der Zeichnung, Szenenliste an/aus |
| `zuletzt.json` | die letzten 8 geöffneten Spiele |
| `nutzungshinweis-zustimmungen.json` | Zustimmungen pro Paket-ID |
| `Pakete\` | Ausweichordner zum Entpacken, wenn neben der ZIP kein Platz oder keine Schreibberechtigung ist |

Die portable Exe entpackt das Programm beim ersten Start nach `%LOCALAPPDATA%\Highlight Desk Viewer\Programm\<Version>` und löscht dabei ältere Versionen.


## Wichtige Abläufe

**Einzelbild-Schritt (seit 2.0.1):** Die Bildrate wird beim Öffnen mit einem unsichtbaren, stummen zweiten Video gemessen und auf übliche Werte gerundet (23,976 bis 120). Ein Schritt springt in die Mitte des Nachbarbildes. Zeigt das Video danach noch dasselbe Bild, wird nachgeschoben. Schnelle Klicks werden gesammelt. Getestet mit 25, 30 und 60 Bildern pro Sekunde.

**ZIP-Paket (seit 2.0.0):** Ziel ist ein Ordner neben der ZIP-Datei. Vorhandene Dateien gleicher Größe und eine vorhandene `.hdspiel` werden nicht überschrieben, so bleiben eigene Szenen und Zeichnungen erhalten. Danach wird bevorzugt die `.hdspiel` geöffnet.

**Update (seit 3.1.0):** `main.js` fragt 15 s nach dem Start und dann alle 6 Stunden `GET /repos/silasgrbwskfotografie/Higlight-Desk/releases` ab (ohne Token). Gezählt werden nur Tags `viewer-vX.Y.Z`, keine Entwürfe und Vorabversionen. Ohne Netz läuft der Viewer still weiter. Installierte Version: das Setup `Highlight-Desk-Viewer-Setup-<Version>.exe` wird nach `%APPDATA%\Highlight Desk Viewer\Update` geladen, geprüft und mit `Start-Process -Verb RunAs ... /S` gestartet. Das Setup beendet den Viewer und startet ihn im stillen Modus selbst neu. Portable (läuft aus `%LOCALAPPDATA%\Highlight Desk Viewer\Programm`) zeigt nur einen Link. Abschalten: Einstellungen, Schalter `updateCheck` in `einstellungen.json`. Zum Testen: `HD_UPDATE_API=http://127.0.0.1:8799` zeigt auf ein nachgebautes GitHub, `HD_UPDATE_PORTABLE=1` erzwingt den Portable-Hinweis.

`electron-updater` wird bewusst nicht benutzt: Er braucht electron-builder samt `latest.yml`, der Viewer baut aber mit eigenen NSIS-Skripten und ohne npm-Pakete.

**Nutzungshinweis (seit 3.0.0):** Wird nach dem Laden einer `.hdspiel` geprüft. Solange er offen ist, blockiert `play()` und alle Videos werden pausiert (außer dem Mess-Video mit `data-nh-ignore`).


## Bauen

Gebaut wird unter Linux, das Ergebnis sind Windows-Exe-Dateien. Für ein Release macht das GitHub selbst: Tag `viewer-vX.Y.Z` pushen, der Workflow `.github/workflows/viewer-release.yml` baut mit `makensis` aus apt und hängt Portable, Setup, ZIP und `Update_Log.txt` an das Release.

Benötigt:
- Electron für Windows als ZIP: `electron-v39.2.0-win32-x64.zip` (GitHub, electron/electron Releases)
- NSIS 3.0.4.1 mit Linux-`makensis`: `nsis-3.0.4.1.7z` aus electron-userland/electron-builder-binaries, entpackt mit 7-Zip
- Python 3 und `unzip`

```bash
cd Quellcode
TOOLS=/pfad/zu/tools ELECTRON_ZIP=/pfad/zu/electron-v39.2.0-win32-x64.zip ./build.sh
# oder mit installiertem NSIS:
MAKENSIS=/usr/bin/makensis ELECTRON_ZIP=/pfad/zu/electron-v39.2.0-win32-x64.zip ./build.sh
```

`TOOLS` ist der Ordner, der `nsis/` enthält. Die Version kommt aus `package.json`. Ergebnis im Ordner `dist/`:
- `Highlight-Desk-Viewer-Portable-<Version>.exe`
- `Highlight-Desk-Viewer-Setup-<Version>.exe`
- `Update_Log.txt`

Der Bau dauert etwa 12 Minuten, weil beide Exe-Dateien das ganze Electron-Programm stark komprimiert enthalten (je etwa 95 MB).


## Versionsschema

- Kleine Anpassungen und Fehlerkorrekturen ändern die hinteren Zahlen (z. B. 2.0.0 auf 2.0.1).
- Ein großer Versionssprung (z. B. 3.0.0) nur für neue Funktionen, die der Nutzer sieht.
- Änderungen im Hintergrund bleiben bei den hinteren Zahlen.
- Jede Version kommt mit Update_Log.txt, die Setup-Exe trägt die Version im Namen.


## Was getestet wurde

Getestet in der Linux-Ausgabe von Electron 39.2.0 mit identischem Programmcode und mit Playwright, nicht unter Windows:

- Öffnen von `.hdspiel`, `state.json`, CSV, Videos und ZIP-Paketen, auch mit Umlauten im Namen
- ZIP64-Paket mit 4,4 GB Video, Ergebnis Byte für Byte gleich
- Einzelbild-Schritt bei 25, 30 und 60 Bildern pro Sekunde, mit und ohne vorheriges Abspielen, 10 schnelle Klicks
- Nutzungshinweis: Zustimmen, erneutes Öffnen ohne Nachfrage, Ablehnen, Leertaste und Esc blockiert
- Zeichnungen an Szenen heften und automatisches Anhalten beim Abspielen

Nicht getestet: Ausführen der Exe-Dateien und des Installers unter echtem Windows, Windows-Dateizuordnung und „Öffnen mit“.


## Bekannte Einschränkungen und offene Punkte

- Die Exe-Dateien sind nicht signiert. Windows SmartScreen warnt beim ersten Start.
- Die Claude-App lädt keine `.exe`-Dateien herunter, die Programme werden als ZIP ausgeliefert.
- Die Programmdatei `Highlight Desk Viewer.exe` im Programmordner zeigt im Task-Manager noch das Standard-Icon von Electron. Portable-Exe, Setup und Verknüpfungen haben das Highlight-Desk-Icon.
- Videos mit HEVC/H.265 spielt der Viewer nicht ab.
- Der Export im Highlight Desk schreibt das Feld `nutzungshinweis` (vor allem den Empfänger) und die `NUTZUNGSHINWEIS.txt` noch nicht ins Paket.
- Kurznamen der Teams aus der `state.json` werden eingelesen, aber nicht in die `.hdspiel` gespeichert.
- Der Text des Nutzungshinweises wurde in diesem Chat formuliert, ohne Zugriff auf den Entwurf aus dem anderen Chat „Viewer Paket für Trainer“. Er ist keine Rechtsberatung.
- Für ein Konverter-Programm (MP4 + CSV zu Paket) gibt es den Prompt in `Konverter-Prompt.md`. In der `replays.csv` beziehen sich die Zeiten auf die jeweilige Aufnahme, deshalb braucht der Konverter einen Zeitversatz.


## Herkunft der Dateien in diesem Paket

Programmcode, Icons, LIESMICH.txt und Update_Log.txt stammen direkt aus dem fertigen Installer 3.0.0 und entsprechen damit genau der ausgelieferten Version. `package.json`, `build.sh` und `installer.nsi` wurden auf den Stand von 3.0.0 gebracht, weil die vorhandenen Kopien ältere Stände waren.
