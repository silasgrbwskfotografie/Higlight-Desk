# Highlight Desk Viewer Creator (Windows Programm)

Eigenes installiertes Programm, nur noch "Paket erstellen". Aktuelle Version 1.3.0 (mit Update Funktion über GitHub).

Der Quellcode von 1.1.0 war verloren. 1.2.0 ist ein Neubau in `src/` mit der Oberfläche aus der 1.1.0 exe und gleichem Paketformat.

**Ablauf:** Video wählen, CSV wählen, Spieldaten und Optionen eintragen, Vorschau, Paket erstellen.

**Ergebnis:** `<Spiel> Viewer-Paket.zip` mit genau einem Ordner `<Spiel>/` und drei Dateien:
- `<Spiel>.hdspiel` (JSON, Format "highlight-desk-spiel" Version 1)
- `<Spiel>.mp4` (H.264 und AAC)
- `NUTZUNGSHINWEIS.txt` (UTF-8 mit BOM, CRLF, vier Kopfzeilen Spiel, Datum, Empfänger, Paket)

`<Spiel>` = "Heim gegen Gast JJJJ-MM-TT". ZIP gespeichert (nicht komprimiert), ZIP64, UTF-8 Namen.

**Regeln:**
- Video: H.264/AAC wird kopiert, sonst (z. B. HEVC) mit ffmpeg umgerechnet. ffmpeg wird im Programmordner, im PATH und bei Highlight Desk gesucht oder von Hand gewählt.
- CSV: `replays.csv` und andere CSVs, Trennzeichen und Spalten werden erkannt.
- Zeitversatz in Sekunden möglich. Szenen außerhalb der Videolänge werden gemeldet.
- Team wird über Teilnamen zugeordnet (z. B. "Groß-Midlum II" passt zu "FT Groß-Midlum II").
- Replays werden standardmäßig weggelassen. Spielstand wird gezählt, Eigentor Regel wählbar.
- Abschnitte: Fußball und Handball über Anpfiff 1. und 2. Halbzeit, Football über vier Viertel Startzeiten. Keine Halbzeitpause als Abschnitt.
- Die Vorlage `NUTZUNGSHINWEIS.txt` wählt man einmal, sie wird gemerkt. Platzhalter: `<spiel>`, `<datum>`, `<empfaenger>`, `<paketId>`.

**Technik:** Go (nur Standardbibliothek), lokaler Server mit Oberfläche in Edge oder Chrome als App Fenster, Windows Dialoge, Installation pro Benutzer ohne Admin.

## Quellcode und Bauen (`src/`)

| Datei | Inhalt |
|---|---|
| `main.go` | Server, API für die Oberfläche, Einstellungen, Ablauf "Paket erstellen", Start des App Fensters |
| `spiel.go` | CSV lesen, Spalten erkennen, Teams zuordnen, Spielstand zählen, Abschnitte und Minuten, .hdspiel und Nutzungshinweis |
| `mp4.go` | Codec, Länge und Bildrate direkt aus der MP4 lesen (ohne ffprobe) |
| `pack.go` | ffmpeg suchen und umrechnen, ZIP packen |
| `win.go` | Windows Dialoge (Datei, Ordner, Meldung) |
| `update.go` | Updates: GitHub Releases abfragen, Setup laden und prüfen |
| `web/` | Oberfläche (aus 1.1.0 übernommen) und Symbol |
| `installer.nsi` | Setup (NSIS), pro Benutzer nach `%LOCALAPPDATA%\Programs\Highlight Desk Viewer Creator` |
| `NUTZUNGSHINWEIS-Vorlage.txt` | Vorlage mit Platzhaltern, wird mit installiert |

Bauen (Git Bash, Go und NSIS installiert): `bash viewer-creator/src/build.sh`. Ergebnis in `viewer-creator/dist/`:
Setup exe, ZIP (Setup + Update_Log + LIESMICH) und `Update_Log.txt`. Tests: `cd viewer-creator/src && go test ./...`
(der Ende-zu-Ende Test braucht ffmpeg).

Einstellungen und die gemerkte Vorlage liegen in `%APPDATA%\Highlight Desk Viewer Creator\`, das Log dort in `creator.log`.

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

## Alte Setups (`Pakete/Paket-Viewer-Creator.zip`, nur lokal)

| Datei | Was |
|---|---|
| `Highlight-Desk-Viewer-Creator-Setup-1.1.0.zip` | Letzte Version vor dem Neubau |
| `Highlight-Desk-Viewer-Creator-Setup-1.0.1.zip` | Alte Version mit Viewer und Öffnen Funktionen |

Installation: ZIP entpacken, Setup starten. Braucht Edge oder Chrome. Installiert pro Benutzer, ohne Admin.
Bei SmartScreen oder Defender: "Weitere Informationen", dann "Trotzdem ausführen".

## Offen
- 1.2.0 einmal von Hand durchklicken: Setup, Dialoge, echtes Spielvideo, Paket im Viewer öffnen.
- Test mit einem Spielvideo über 4 GB (ZIP64).
