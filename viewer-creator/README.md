# Highlight Desk Viewer Creator (Windows Programm)

Eigenes installiertes Programm, nur noch "Paket erstellen". Letzte Version 1.1.0 (`Highlight-Desk-Viewer-Creator-Setup-1.1.0.zip`).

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

## Inhalt dieser ZIP

| Datei | Was |
|---|---|
| `Highlight-Desk-Viewer-Creator-Setup-1.1.0.zip` | Aktuelle Version, nur Paket erstellen |
| `Highlight-Desk-Viewer-Creator-Setup-1.0.1.zip` | Alte Version mit Viewer und Öffnen Funktionen |

Installation: ZIP entpacken, Setup starten. Braucht Edge oder Chrome. Installiert pro Benutzer, ohne Admin.
Bei SmartScreen oder Defender: "Weitere Informationen", dann "Trotzdem ausführen".

## Offen
- Version 1.1.0 auf Windows testen (Umwandlung nur auf Linux getestet).
