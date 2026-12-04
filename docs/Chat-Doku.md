# Highlight Desk: Dokumentation aus dem Chat

Stand: 04.12.2026. Zusammenfassung der Arbeit an Highlight Desk, Viewer Creator und Training App.
Die vollständige Liste aller Versionen von Highlight Desk (1.0.0 bis 2.48.0) steht in `Update_Log.txt`.

## Inhalt dieser ZIP

| Datei | Was |
|---|---|
| `Highlight-Desk-Setup-2.48.0.exe` | Setup für Windows, aktuelle Version |
| `Highlight-Desk-2.48.0.zip` | Gleiche Version als ZIP ohne Setup |
| `Yami_HighlightDesk.ovt` | Eigenes OBS Theme (auch einzeln zum Kopieren) |
| `Update_Log.txt` | Alle Versionen mit Änderungen |
| `Football-Leiste-Vorschau.png` | Vorschau der Football Punkteleiste (Demo) |
| `Highlight-Desk-Viewer-Creator-Setup-1.1.0.zip` | Viewer Creator (Paket erstellen), Setup |
| `Highlight-Desk-Training-0.5.1.zip` | Android Studio Projekt der Training App |
| `Weitere/` | Demo, Logo, Stream Deck Symbole, Hintergründe, Windows Theme, Etiketten, Musik, Werbung |
| `Highlight-Desk-Chat-Doku.md` | Diese Datei |

Bei SmartScreen oder Defender: "Weitere Informationen", dann "Trotzdem ausführen".

---

## 1. Highlight Desk (Hauptsystem)

Python Server (nur Standardbibliothek) mit Weboberfläche, steuert OBS über WebSocket.
Installation nach `C:\Program Files`, Clips nach `Videos\Highlight Desk`, Spielaufnahme nach `Videos\Highlight Desk Aufnahmen`.

### 2.45.0: Speicherort im Highlight Editor
- Unter "Exportieren" gibt es "Ordner wählen". Jeder Ordner geht, auch ein Netzlaufwerk aus dem Explorer.
- Danach landen Clips, Replays und die Clip ZIP direkt dort statt im Download Ordner. Gleiche Namen bekommen (2), (3) usw.
- Auswahl gilt pro Browser und Rechner. Nach einem Browser Neustart fragt Chrome oder Edge beim ersten Klick einmal nach der Erlaubnis.
- Klappt das Speichern nicht, wird normal heruntergeladen. "Zurücksetzen" stellt den Standard wieder her.
- Voraussetzung: Chrome oder Edge und https.

### 2.46.0: Timeouts bei American Football
- Drei Striche unter jedem Teamnamen, jede Auszeit blendet einen aus, zur Halbzeit wieder drei.
- Timeout Einblendung im Scoreboard (Team, verbleibende Timeouts, Viertel).
- Beides schaltbar unter Einstellungen, Anzeige.
- Die Auszeit muss im Tagger Heim oder Gast zugeordnet sein.

### 2.47.0 bis 2.47.2: Neue Football Punkteleiste und Szene
- Leiste im TV Stil: Heim mit Logo und Timeouts, Punkte, Viertel (1ST bis 4TH) in der Mitte, Punkte, Gast gespiegelt.
- Teamfarben als Verlauf, Farbstreifen unter der Leiste, Down und Distance als gelber Reiter über der Mitte.
- Schrift Bahnschrift (bei Windows dabei). Lange Teamnamen werden automatisch kleiner.
- 2.47.1: Leiste deutlich größer, Logos frei stehend ohne Kreis.
- 2.47.1: Einblendungen (Timeout, Touchdown) hängen direkt an der Leiste und fahren dahinter hervor. Down und Distance wird solange ausgeblendet.
- 2.47.2: Einblendungen schmaler, bündig auf dem geraden Teil der Leiste.
- Neue OBS Szene "Spiel Football" mit Leiste unten mittig. Beim ersten Anlegen übernimmt sie Kamera und Aufnahmequellen aus "Spiel". Sponsoren und Übergänge sind auch drin.
- Die Automatik schaltet bei American Football zu Spielbeginn und nach der Halbzeit in "Spiel Football".
- Scoreboard Adresse kann `pos=bc` (unten mittig) und `pos=tc` (oben mittig). Die alte Leiste gibt es mit `style=classic`.

### 2.48.0: Eigenes OBS Theme
- Theme "Highlight Desk": dunkles Grün, grüne Akzente, Stream und Aufnahme in Torinrot.
- Variante von Yami nach dem Muster der Stile, die OBS mitliefert. Braucht OBS 30 oder neuer.
- Highlight Desk kopiert es beim Start nach `%APPDATA%\obs-studio\themes`.
- In OBS: Einstellungen, Darstellung, Thema "Yami", Stil "Highlight Desk". OBS einmal neu starten.
- Von Hand: `Yami_HighlightDesk.ovt` in den Ordner oben kopieren.

### Hinweise zum Test
- Leiste und Einblendungen im Browser mit der Demo Ansicht geprüft, Szenen Einrichtung mit einem nachgebauten OBS.
- Nicht in einem echten OBS und nicht mit dem installierten Setup getestet.
- Ab 2.46.0 wurden die neuen Programmdateien in die bestehende Setup exe eingesetzt (Quellcode des Setups war nach einem Zurücksetzen der Umgebung weg). Inhalt geprüft, auf Windows nicht gestartet. Falls das Setup nicht läuft: Inhalt der ZIP über den Programmordner kopieren.

---

## 2. Highlight Desk Viewer Creator (Windows Programm)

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

---

## 3. Highlight Desk Training (Android App, Tablet)

Training mit Kamera oder Capture Card auf externe SSD aufnehmen und auswerten. Letzte Version 0.5.1 (`Highlight-Desk-Training-0.5.1.zip`, Android Studio Projekt).

| Version | Inhalt |
|---|---|
| 0.3.0 | Analyse im Vollbild wie im Highlight Desk (Schleife A/B, Merkliste, Zum Ereignis, Zeichnen) |
| 0.4.0 | USB Kamera (UVC) über "Extern (USB)". Hat gebaut. |
| 0.5.0 | Clip pro Play |
| 0.5.1 | Analyse zeigt alle Plays der aktuellen Session |

**Clip pro Play (0.5.0):**
- Feld "Play" optional (frei oder aus `playbook.txt` im SSD Ordner, ein Play pro Zeile).
- Offense Run, Offense Pass, Defense Run, Defense Pass oder Special Teams startet sofort einen eigenen Clip.
- Danach nur Ergebnis Knöpfe (z. B. Touchdown, Komplett, Unvollständig, Sack, Interception, Fumble). Ein Tipp beendet und speichert.
- Dateiname: `007 Offense Run Power.mp4`, fortlaufend.
- Ein Ordner pro Session mit `Plays.csv` (Nr, Seite, Typ, Play, Ergebnis, Datei, Dauer).
- "Neue Session" setzt den Zähler zurück.

**Analyse (0.5.1):**
- Links alle Plays der Session, Tipp lädt den Clip.
- Filter Alle, Offense, Defense, Allgemein, Merkliste. "Marker zurück/weiter" springt zum vorherigen oder nächsten Play.
- "Session neu laden" holt neue Plays nach. Es wird die zuletzt aufgenommene Session gezeigt.

**Offen:** 0.5.0 und 0.5.1 sind nicht kompiliert und nicht getestet. Ideen: Filter nach Typ und Ergebnis, Sessionauswahl, Playbook richtig einpflegen.

---

## 4. Sonstiges aus dem Chat

**Powerstation (AFERIY 2400 W, 2048 Wh) als USV:**
- Nutzbar etwa 1750 Wh. Geschätzter Verbrauch des Setups (PC mit OBS, Monitor, Kommentator Notebook, Router, Kleinkram): 220 bis 310 W.
- Laufzeit grob 5 bis 7 Stunden. Genau: 1750 geteilt durch die angezeigten Watt.
- Umschaltzeit prüfen (unter etwa 20 ms läuft ein PC meist durch) und vorher testen.

**Offene Punkte:**
- Football Leiste, Timeouts, Szene "Spiel Football" und OBS Theme in echtem OBS testen.
- Training App 0.5.x bauen und auf dem Tablet testen.
- Viewer Creator 1.1.0 auf Windows testen.
